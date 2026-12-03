from flask import Flask, abort, jsonify, request, send_from_directory, session
from flask_cors import CORS
import sqlite3
import hashlib
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=None)
app.secret_key = "super-secret-key"

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False
)
CORS(app, supports_credentials=True)
# CORS(app, origins=["http://localhost:5000", "http://127.0.0.1:5000", "http://localhost:5500", "http://127.0.0.1:5500"])

# Database configuration
DATABASE = 'chat_app.db'

def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database with required tables"""
    conn = get_db_connection()
    
    # Create users table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    ''')
    
    # Create messages table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            recipient_id INTEGER,
            content TEXT NOT NULL,
            message_type TEXT DEFAULT 'text',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sender_id) REFERENCES users (id),
            FOREIGN KEY (recipient_id) REFERENCES users (id)
        )
    ''')
    
    # Create conversations table (for future group chat functionality)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            created_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES users (id)
        )
    ''')
    
    # Create conversation_members table
    conn.execute('''
        CREATE TABLE IF NOT EXISTS conversation_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversation_id) REFERENCES conversations (id),
            FOREIGN KEY (user_id) REFERENCES users (id),
            UNIQUE(conversation_id, user_id)
        )
    ''')
    
    # Create a default general conversation
    conn.execute('''
        INSERT OR IGNORE INTO conversations (id, name, description, created_by) 
        VALUES (1, 'General Chat', 'Welcome to the general chat room', 1)
    ''')
    
    conn.commit()
    conn.close()

def hash_password(password):
    """Hash password using SHA-256"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, password_hash):
    """Verify password against hash"""
    return hash_password(password) == password_hash

@app.route('/api/register', methods=['POST'])
def register():
    """Register a new user"""
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        full_name = data.get('full_name', '').strip()
        password = data.get('password', '')
        
        # Validation
        if not username or not full_name or not password:
            return jsonify({'error': 'All fields are required'}), 400
        
        if len(username) < 3:
            return jsonify({'error': 'Username must be at least 3 characters'}), 400
        
        if len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        if not username.replace('_', '').isalnum():
            return jsonify({'error': 'Username can only contain letters, numbers, and underscores'}), 400
        
        conn = get_db_connection()
        
        # Check if username already exists
        existing_user = conn.execute(
            'SELECT id FROM users WHERE username = ?', (username,)
        ).fetchone()
        
        if existing_user:
            conn.close()
            return jsonify({'error': 'Username already exists'}), 400
        
        # Create new user
        password_hash = hash_password(password)
        cursor = conn.execute(
            'INSERT INTO users (username, full_name, password_hash) VALUES (?, ?, ?)',
            (username, full_name, password_hash)
        )
        
        user_id = cursor.lastrowid
        
        # Add user to general conversation
        conn.execute(
            'INSERT INTO conversation_members (conversation_id, user_id) VALUES (?, ?)',
            (1, user_id)
        )
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'User registered successfully',
            'user_id': user_id,
            'username': username
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def login():
    """Login user"""
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username or not password:
            return jsonify({'error': 'Username and password are required'}), 400
        
        conn = get_db_connection()
        user = conn.execute(
            'SELECT id, username, full_name, password_hash FROM users WHERE username = ?',
            (username,)
        ).fetchone()
        
        if not user or not verify_password(password, user['password_hash']):
            conn.close()
            return jsonify({'error': 'Invalid username or password'}), 401
        
        # Update last login
        conn.execute(
            'UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?',
            (user['id'],)
        )
        conn.commit()
        conn.close()
        
        # Store user info in session
        session['user_id'] = user['id']
        session['username'] = user['username']
        
        return jsonify({
            'message': 'Login successful',
            'user': {
                'id': user['id'],
                'username': user['username'],
                'full_name': user['full_name']
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/logout', methods=['POST'])
def logout():
    """Logout user"""
    session.clear()
    return jsonify({'message': 'Logged out successfully'}), 200

@app.route('/api/messages', methods=['GET'])
def get_messages():
    """Get all messages"""
    try:
        conn = get_db_connection()
        messages = conn.execute('''
            SELECT m.id, m.content, m.created_at, u.username, u.full_name
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.recipient_id IS NULL
            ORDER BY m.created_at ASC
        ''').fetchall()
        
        conn.close()
        
        message_list = []
        for msg in messages:
            message_list.append({
                'id': msg['id'],
                'content': msg['content'],
                'sender': msg['username'],
                'sender_name': msg['full_name'],
                'timestamp': msg['created_at']
            })
        
        return jsonify({'messages': message_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/messages', methods=['POST'])
def send_message():
    """Send a new message"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'User not authenticated'}), 401
        
        data = request.get_json()
        content = data.get('content', '').strip()
        
        if not content:
            return jsonify({'error': 'Message content is required'}), 400
        
        conn = get_db_connection()
        cursor = conn.execute(
            'INSERT INTO messages (sender_id, recipient_id, content) VALUES (?, ?, ?)',
            (session['user_id'], None, content)
        )
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'Message sent successfully',
            'message_id': cursor.lastrowid
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/users', methods=['GET'])
def get_users():
    """Get all users"""
    try:
        conn = get_db_connection()
        users = conn.execute(
            'SELECT id, username, full_name, created_at, last_login FROM users ORDER BY username'
        ).fetchall()
        
        conn.close()
        
        user_list = []
        for user in users:
            user_list.append({
                'id': user['id'],
                'username': user['username'],
                'full_name': user['full_name'],
                'created_at': user['created_at'],
                'last_login': user['last_login']
            })
        
        return jsonify({'users': user_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/users', methods=['POST'])
def add_user_to_chat():
    """Add a new user to the general chat"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'User not authenticated'}), 401
        
        data = request.get_json()
        username = data.get('username', '').strip()
        full_name = data.get('full_name', '').strip()
        password = data.get('password', '')
        
        # Validation
        if not username or not full_name or not password:
            return jsonify({'error': 'All fields are required'}), 400
        
        if len(username) < 3:
            return jsonify({'error': 'Username must be at least 3 characters'}), 400
        
        if len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400
        
        conn = get_db_connection()
        
        # Check if username already exists
        existing_user = conn.execute(
            'SELECT id FROM users WHERE username = ?', (username,)
        ).fetchone()
        
        if existing_user:
            conn.close()
            return jsonify({'error': 'Username already exists'}), 400
        
        # Create new user
        password_hash = hash_password(password)
        cursor = conn.execute(
            'INSERT INTO users (username, full_name, password_hash) VALUES (?, ?, ?)',
            (username, full_name, password_hash)
        )
        
        user_id = cursor.lastrowid
        
        # Add user to general conversation
        conn.execute(
            'INSERT INTO conversation_members (conversation_id, user_id) VALUES (?, ?)',
            (1, user_id)
        )
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'User added to chat successfully',
            'user': {
                'id': user_id,
                'username': username,
                'full_name': full_name
            }
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/private-messages/<int:other_user_id>', methods=['GET'])
def get_private_messages(other_user_id):
    """Get private messages between current user and another user"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'User not authenticated'}), 401
        
        current_user_id = session['user_id']
        
        conn = get_db_connection()
        messages = conn.execute('''
            SELECT m.id, m.content, m.created_at, u.username, u.full_name, m.sender_id
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE (m.sender_id = ? AND m.recipient_id = ?) OR (m.sender_id = ? AND m.recipient_id = ?)
            ORDER BY m.created_at ASC
        ''', (current_user_id, other_user_id, other_user_id, current_user_id)).fetchall()
        
        conn.close()
        
        message_list = []
        for msg in messages:
            message_list.append({
                'id': msg['id'],
                'content': msg['content'],
                'sender': msg['username'],
                'sender_name': msg['full_name'],
                'sender_id': msg['sender_id'],
                'timestamp': msg['created_at']
            })
        
        return jsonify({'messages': message_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/private-messages/<int:other_user_id>', methods=['POST'])
def send_private_message(other_user_id):
    """Send a private message to another user"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'User not authenticated'}), 401
        
        current_user_id = session['user_id']
        data = request.get_json()
        content = data.get('content', '').strip()
        
        if not content:
            return jsonify({'error': 'Message content is required'}), 400
        
        # Check if recipient exists
        conn = get_db_connection()
        recipient = conn.execute(
            'SELECT id, username FROM users WHERE id = ?', (other_user_id,)
        ).fetchone()
        
        if not recipient:
            conn.close()
            return jsonify({'error': 'Recipient not found'}), 404
        
        # Insert private message
        cursor = conn.execute(
            'INSERT INTO messages (sender_id, recipient_id, content) VALUES (?, ?, ?)',
            (current_user_id, other_user_id, content)
        )
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'Private message sent successfully',
            'message_id': cursor.lastrowid
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/conversations', methods=['GET'])
def get_user_conversations():
    """Get all conversations for the current user"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'User not authenticated'}), 401
        
        current_user_id = session['user_id']
        
        conn = get_db_connection()
        
        # Get conversations where current user has sent or received messages
        conversations = conn.execute('''
            SELECT DISTINCT 
                CASE 
                    WHEN m.sender_id = ? THEN m.recipient_id
                    WHEN m.recipient_id = ? THEN m.sender_id
                END as other_user_id,
                u.username as other_username,
                u.full_name as other_full_name,
                MAX(m.created_at) as last_message_time
            FROM messages m
            JOIN users u ON (
                CASE 
                    WHEN m.sender_id = ? THEN m.recipient_id
                    WHEN m.recipient_id = ? THEN m.sender_id
                END = u.id
            )
            WHERE (m.sender_id = ? OR m.recipient_id = ?) 
            AND m.recipient_id IS NOT NULL
            GROUP BY other_user_id, u.username, u.full_name
            ORDER BY last_message_time DESC
        ''', (current_user_id, current_user_id, current_user_id, current_user_id, current_user_id, current_user_id)).fetchall()
        
        conn.close()
        
        conversation_list = []
        for conv in conversations:
            conversation_list.append({
                'user_id': conv['other_user_id'],
                'username': conv['other_username'],
                'full_name': conv['other_full_name'],
                'last_message_time': conv['last_message_time']
            })
        
        return jsonify({'conversations': conversation_list}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/check-auth', methods=['GET'])
def check_auth():
    """Check if user is authenticated"""
    if 'user_id' in session:
        return jsonify({
            'authenticated': True,
            'user': {
                'id': session['user_id'],
                'username': session['username']
            }
        }), 200
    else:
        return jsonify({'authenticated': False}), 401




FRONTEND_FILES = {
    "index.html",
    "login.html",
    "login-styles.css",
    "auth-script.js",
    "chat.html",
    "chat-styles.css",
    "chat-script.js",
}


@app.route("/", defaults={"path": "index.html"})
@app.route("/<path:path>")
def serve_frontend(path):
    if path == "api" or path.startswith("api/"):
        return jsonify({"error": "API route not found"}), 404

    if path not in FRONTEND_FILES:
        abort(404)

    return send_from_directory(BASE_DIR, path)


if __name__ == '__main__':
    init_db()
    app.run(debug=False, host='0.0.0.0', port=5000)
