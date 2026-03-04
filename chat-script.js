// Chat Application JavaScript
class ChatManager {
    constructor() {
        this.messages = [];
        this.currentConversation = 'general';
        this.currentUser = null;
        this.currentConversationId = null; // For private conversations
        this.init();
    }

    init() {
        this.checkAuthState();
        this.setupEventListeners();
        this.loadConversationsFromServer(); // Load conversations from server
        this.loadMessages();
        this.setupMessagePolling();
    }

    checkAuthState() {
        // Check if user is logged in
        const storedUser = localStorage.getItem('currentUser');
        if (!storedUser) {
            // User not logged in, redirect to login
            window.location.href = 'login.html';
            return;
        }
        
        this.currentUser = JSON.parse(storedUser);
        this.updateUserDisplay();
    }

    updateUserDisplay() {
        const usernameElement = document.getElementById('current-username');
        if (usernameElement && this.currentUser) {
            usernameElement.textContent = this.currentUser.username;
        }
    }

    setupEventListeners() {
        // Send message
        const sendBtn = document.getElementById('send-btn');
        const messageInput = document.getElementById('message-input');
        
        if (sendBtn) sendBtn.addEventListener('click', () => this.sendMessage());
        if (messageInput) {
            messageInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendMessage();
                }
            });
        }

        // Search functionality
        const searchInput = document.getElementById('search-input');
        if (searchInput) {
            searchInput.addEventListener('input', (e) => this.handleSearch(e.target.value));
        }

        // Conversation switching
        const conversationItems = document.querySelectorAll('.conversation-item');
        conversationItems.forEach(item => {
            item.addEventListener('click', () => this.switchConversation(item));
        });

        // Logout functionality
        const logoutBtn = document.getElementById('logout-btn');
        if (logoutBtn) {
            logoutBtn.addEventListener('click', () => this.logout());
        }


        // New conversation functionality
        const newConversationBtn = document.getElementById('new-conversation-btn');
        if (newConversationBtn) {
            newConversationBtn.addEventListener('click', () => this.openNewConversationModal());
        }

        // Modal functionality
        const closeModalBtn = document.getElementById('close-modal-btn');
        const modal = document.getElementById('new-conversation-modal');
        if (closeModalBtn) {
            closeModalBtn.addEventListener('click', () => this.closeNewConversationModal());
        }
        if (modal) {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) {
                    this.closeNewConversationModal();
                }
            });
        }

        // User search functionality
        const userSearchInput = document.getElementById('user-search-input');
        if (userSearchInput) {
            userSearchInput.addEventListener('input', (e) => this.handleUserSearch(e.target.value));
        }
    }

    async sendMessage() {
        const messageInput = document.getElementById('message-input');
        if (!messageInput) return;
        
        const messageText = messageInput.value.trim();
        if (!messageText) return;

        try {
            console.log('Sending message:', messageText);
            
            let url, body;
            
            if (this.currentConversation === 'general chat') {
                // Send to general chat
                url = '/api/messages';
                body = { content: messageText };
            } else if (this.currentConversationId) {
                // Send private message
                url = `/api/private-messages/${this.currentConversationId}`;
                body = { content: messageText };
            } else {
                alert('Invalid conversation');
                return;
            }
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(body),
                credentials: 'include'
            });

            console.log('Response status:', response.status);
            console.log('Response ok:', response.ok);

            if (response.ok) {
                const data = await response.json();
                console.log('Message sent successfully:', data);
                messageInput.value = '';
                // Reload messages to get the latest
                this.loadMessages();
            } else {
                const data = await response.json();
                console.error('Failed to send message:', data);
                alert(`Failed to send message: ${data.error || 'Unknown error'}`);
            }
        } catch (error) {
            console.error('Error sending message:', error);
            alert(`Network error: ${error.message}. Please check if the server is running on port 5000.`);
        }
    }

    addMessage(message) {
        this.messages.push(message);
        this.displayMessage(message);
    }

    displayMessage(message) {
        const chatMessages = document.getElementById('chat-messages');
        if (!chatMessages) return;
        
        const messageDiv = document.createElement('div');
        const isOwnMessage = message.sender === this.currentUser?.username;
        messageDiv.className = `message ${isOwnMessage ? 'sent' : 'received'}`;
        
        const timestamp = new Date(message.created_at || message.timestamp);
        const timeString = timestamp.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
        
        // Use sender_name (full name) for display, fallback to sender (username)
        const displayName = message.sender_name || message.sender || 'Unknown';
        
        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fas fa-user"></i>
            </div>
            <div class="message-content">
                <div class="message-header">
                    <span class="sender">${this.escapeHtml(displayName)}</span>
                    <span class="timestamp">${timeString}</span>
                </div>
                <p>${this.escapeHtml(message.content || message.text)}</p>
            </div>
        `;

        chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    async loadMessages() {
        try {
            let url;
            
            if (this.currentConversation === 'general chat') {
                url = '/api/messages';
            } else if (this.currentConversationId) {
                url = `/api/private-messages/${this.currentConversationId}`;
            } else {
                console.log('No valid conversation to load messages for');
                return;
            }
            
            const response = await fetch(url, {
                credentials: 'include'
            });

            if (response.ok) {
                const data = await response.json();
                // Store previous message count to detect new messages
                const previousCount = this.messages.length;
                this.messages = data.messages;
                
                // Always refresh display for current conversation
                this.displayAllMessages();
                
                // Log new messages for debugging
                if (this.messages.length > previousCount) {
                    console.log(`Loaded ${this.messages.length} messages (${this.messages.length - previousCount} new)`);
                }
            } else {
                console.error('Failed to load messages');
            }
        } catch (error) {
            console.error('Error loading messages:', error);
        }
    }

    displayAllMessages() {
        const chatMessages = document.getElementById('chat-messages');
        if (!chatMessages) return;
        
        chatMessages.innerHTML = '';
        
        if (this.messages.length === 0) {
            // Only show welcome message for general chat
            if (this.currentConversation === 'general chat') {
                const welcomeMessage = {
                    id: 1,
                    content: "Welcome to the chat! Start typing to begin your conversation.",
                    sender: "System",
                    created_at: new Date().toISOString(),
                    type: "received"
                };
                this.displayMessage(welcomeMessage);
            }
            // For private chats, show empty state (no placeholder message)
        } else {
            // Sort messages by timestamp to ensure proper order
            const sortedMessages = [...this.messages].sort((a, b) => {
                const timeA = new Date(a.created_at || a.timestamp);
                const timeB = new Date(b.created_at || b.timestamp);
                return timeA - timeB;
            });
            
            sortedMessages.forEach(message => this.displayMessage(message));
        }
    }

    switchConversation(conversationItem) {
        // Remove active class from all items
        document.querySelectorAll('.conversation-item').forEach(item => {
            item.classList.remove('active');
        });

        // Add active class to clicked item
        conversationItem.classList.add('active');

        // Update current conversation
        const conversationTitle = conversationItem.querySelector('h4');
        if (conversationTitle) {
            this.currentConversation = conversationTitle.textContent.toLowerCase();
        }
        
        // Check if this is a private conversation
        const conversationId = conversationItem.dataset.conversationId;
        if (conversationId) {
            this.currentConversationId = parseInt(conversationId);
        } else {
            this.currentConversationId = null;
        }
        
        // Clear messages and load conversation-specific messages
        const chatMessages = document.getElementById('chat-messages');
        if (chatMessages) {
            chatMessages.innerHTML = '';
            this.loadMessages();
        }
    }

    handleSearch(query) {
        const conversationItems = document.querySelectorAll('.conversation-item');
        
        conversationItems.forEach(item => {
            const title = item.querySelector('h4');
            const preview = item.querySelector('p');
            
            if (title && preview) {
                const titleText = title.textContent.toLowerCase();
                const previewText = preview.textContent.toLowerCase();
                const shouldShow = titleText.includes(query.toLowerCase()) || previewText.includes(query.toLowerCase());
                
                item.style.display = shouldShow ? 'flex' : 'none';
            }
        });
    }

    async logout() {
        try {
            await fetch('/api/logout', {
                method: 'POST',
                credentials: 'include'
            });
        } catch (error) {
            console.error('Logout error:', error);
        } finally {
            // Clear user data from localStorage
            localStorage.removeItem('currentUser');
            
            // Redirect to login page
            window.location.href = 'login.html';
        }
    }

    setupMessagePolling() {
        // Poll for new messages every 3 seconds
        setInterval(() => {
            // Poll for both general chat and private conversations
            this.loadMessages();
        }, 3000);
    }


    scrollToBottom() {
        const chatMessages = document.getElementById('chat-messages');
        if (chatMessages) {
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // New conversation functionality
    openNewConversationModal() {
        const modal = document.getElementById('new-conversation-modal');
        if (modal) {
            modal.classList.add('show');
            this.loadUsers();
        }
    }

    closeNewConversationModal() {
        const modal = document.getElementById('new-conversation-modal');
        if (modal) {
            modal.classList.remove('show');
            // Clear search and selection
            const userSearchInput = document.getElementById('user-search-input');
            if (userSearchInput) {
                userSearchInput.value = '';
            }
            this.clearUserSelection();
        }
    }

    async loadUsers() {
        try {
            const response = await fetch('/api/users', {
                credentials: 'include'
            });

            if (response.ok) {
                const data = await response.json();
                this.displayUsers(data.users);
            } else {
                console.error('Failed to load users');
                this.displayNoUsersMessage('Failed to load users');
            }
        } catch (error) {
            console.error('Error loading users:', error);
            this.displayNoUsersMessage('Network error. Please try again.');
        }
    }

    displayUsers(users) {
        const usersList = document.getElementById('users-list');
        if (!usersList) return;

        // Filter out current user
        const otherUsers = users.filter(user => user.id !== this.currentUser?.id);

        if (otherUsers.length === 0) {
            this.displayNoUsersMessage('No other users found');
            return;
        }

        usersList.innerHTML = '';
        otherUsers.forEach(user => {
            const userItem = document.createElement('div');
            userItem.className = 'user-item';
            userItem.dataset.userId = user.id;
            userItem.dataset.username = user.username;
            
            userItem.innerHTML = `
                <div class="user-avatar">
                    <i class="fas fa-user"></i>
                </div>
                <div class="user-info">
                    <h4>${this.escapeHtml(user.username)}</h4>
                    <p>${this.escapeHtml(user.full_name)}</p>
                </div>
                <button class="start-chat-btn" onclick="chatManager.startConversationWithUser(${user.id}, '${this.escapeHtml(user.username)}')">
                    Start Chat
                </button>
            `;

            userItem.addEventListener('click', (e) => {
                if (!e.target.classList.contains('start-chat-btn')) {
                    this.selectUser(userItem);
                }
            });

            usersList.appendChild(userItem);
        });
    }

    displayNoUsersMessage(message) {
        const usersList = document.getElementById('users-list');
        if (!usersList) return;

        usersList.innerHTML = `
            <div class="no-users-message">
                <i class="fas fa-users"></i>
                <h4>No Users Available</h4>
                <p>${message}</p>
            </div>
        `;
    }

    selectUser(userItem) {
        // Remove selection from all users
        document.querySelectorAll('.user-item').forEach(item => {
            item.classList.remove('selected');
        });
        
        // Select current user
        userItem.classList.add('selected');
    }

    clearUserSelection() {
        document.querySelectorAll('.user-item').forEach(item => {
            item.classList.remove('selected');
        });
    }

    handleUserSearch(query) {
        const userItems = document.querySelectorAll('.user-item');
        const searchTerm = query.toLowerCase();

        userItems.forEach(item => {
            const username = item.dataset.username.toLowerCase();
            const fullName = item.querySelector('.user-info p').textContent.toLowerCase();
            const shouldShow = username.includes(searchTerm) || fullName.includes(searchTerm);
            
            item.style.display = shouldShow ? 'flex' : 'none';
        });
    }

    startConversationWithUser(userId, username) {
        // Check if conversation already exists
        const existingConversation = document.querySelector(`[data-conversation-id="${userId}"]`);
        
        if (existingConversation) {
            // Conversation already exists, just switch to it
            this.switchConversation(existingConversation);
        } else {
            // Create a new conversation item with user ID
            // The conversation name should be the other user's name
            this.addConversationToList(username, `Chat with ${username}`, userId);
            
            // Switch to the new conversation
            const newConversation = document.querySelector(`[data-conversation-id="${userId}"]`);
            if (newConversation) {
                this.switchConversation(newConversation);
            }
        }
        
        // Close the modal
        this.closeNewConversationModal();
    }

    addConversationToList(name, description, userId = null) {
        const conversations = document.querySelector('.conversations');
        if (!conversations) return;

        const conversationItem = document.createElement('div');
        conversationItem.className = 'conversation-item';
        conversationItem.dataset.conversationName = name.toLowerCase();
        if (userId) {
            conversationItem.dataset.conversationId = userId;
        }
        
        conversationItem.innerHTML = `
            <div class="conversation-avatar">
                <i class="fas fa-user"></i>
            </div>
            <div class="conversation-details">
                <h4>${this.escapeHtml(name)}</h4>
                <p>${this.escapeHtml(description)}</p>
            </div>
            <div class="conversation-time">Now</div>
        `;

        conversationItem.addEventListener('click', () => this.switchConversation(conversationItem));
        conversations.appendChild(conversationItem);
        
        // Save conversations after adding new one
        this.saveConversations();
    }

    switchToConversation(conversationName) {
        const conversationItem = document.querySelector(`[data-conversation-name="${conversationName.toLowerCase()}"]`);
        if (conversationItem) {
            this.switchConversation(conversationItem);
        }
    }

    // Save conversations to localStorage
    saveConversations() {
        const conversations = [];
        document.querySelectorAll('.conversation-item').forEach(item => {
            const name = item.querySelector('h4').textContent;
            const description = item.querySelector('p').textContent;
            const conversationId = item.dataset.conversationId;
            
            conversations.push({
                name: name,
                description: description,
                conversationId: conversationId
            });
        });
        
        localStorage.setItem('savedConversations', JSON.stringify(conversations));
    }

    // Load conversations from server
    async loadConversationsFromServer() {
        try {
            const response = await fetch('/api/conversations', {
                credentials: 'include'
            });

            if (response.ok) {
                const data = await response.json();
                data.conversations.forEach(conv => {
                    // Check if conversation already exists to prevent duplicates
                    const existingConversation = document.querySelector(`[data-conversation-id="${conv.user_id}"]`);
                    if (!existingConversation) {
                        // Create conversation with the other user's name
                        this.addConversationToList(conv.username, `Chat with ${conv.username}`, conv.user_id);
                    }
                });
            } else {
                console.error('Failed to load conversations from server');
            }
        } catch (error) {
            console.error('Error loading conversations from server:', error);
        }
    }

    // Load saved conversations from localStorage (fallback)
    loadSavedConversations() {
        const saved = localStorage.getItem('savedConversations');
        if (saved) {
            try {
                const conversations = JSON.parse(saved);
                conversations.forEach(conv => {
                    if (conv.conversationId) {
                        // Check if conversation already exists to prevent duplicates
                        const existingConversation = document.querySelector(`[data-conversation-id="${conv.conversationId}"]`);
                        if (!existingConversation) {
                            // This is a private conversation that doesn't exist yet
                            this.addConversationToList(conv.name, conv.description, parseInt(conv.conversationId));
                        }
                    }
                });
            } catch (error) {
                console.error('Error loading saved conversations:', error);
            }
        }
    }
}

// Initialize the chat manager
const chatManager = new ChatManager();
