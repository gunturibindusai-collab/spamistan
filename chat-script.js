// Chat Application JavaScript
class ChatManager {
    constructor() {
        this.messages = [];
        this.currentConversation = 'general chat';
        this.historyVersion = 0;
        this.pendingHistory = null;
        this.hasOlder = false;
        this.currentUser = null;
        this.currentConversationId = null; // For private conversations
        this.init();
    }

    async init() {
        if (!await this.checkAuthState()) return;
        this.setupEventListeners();
        this.loadConversationsFromServer(); // Load conversations from server
        this.loadMessages();
        this.setupMessagePolling();
    }

    async checkAuthState() {
        try {
            const response = await fetch('/api/check-auth');
            if (response.status === 401) {
                window.location.replace('login.html');
                return false;
            }
            if (!response.ok) throw new Error('Could not check session');
            this.currentUser = (await response.json()).user;
            this.updateUserDisplay();
            return true;
        } catch {
            alert('Could not connect to Spamistan. Reload to try again.');
            return false;
        }
    }

    updateUserDisplay() {
        const usernameElement = document.getElementById('current-username');
        if (usernameElement && this.currentUser) {
            usernameElement.textContent = this.currentUser.username;
        }
    }

    setupEventListeners() {
        document.getElementById('older-messages').addEventListener('click', () => this.loadMessages(true));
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

            
            let url, body;
            
            if (this.currentConversationId === null) {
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
            
            const response = await apiFetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(body),
                credentials: 'include'
            });



            if (response.ok) {
                const data = await response.json();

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
                    <span class="sender"></span>
                    <span class="timestamp"></span>
                </div>
                <p></p>
            </div>
        `;

        messageDiv.querySelector('.sender').textContent = displayName;
        messageDiv.querySelector('.timestamp').textContent = timeString;
        messageDiv.querySelector('p').textContent = message.content ?? message.text ?? '';
        chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    async loadMessages(older = false) {
        const version = this.historyVersion;
        if (this.pendingHistory === version || (older && !this.hasOlder)) return;
        this.pendingHistory = version;
        const previousFirst = this.messages.at(0)?.id;
        const previousLast = this.messages.at(-1)?.id;
        const endpoint = this.currentConversationId === null
            ? '/api/messages'
            : `/api/private-messages/${this.currentConversationId}`;
        const query = older ? `?before=${previousFirst}` : previousLast ? `?since=${previousLast}` : '';
        try {
            const response = await fetch(endpoint + query);
            if (version !== this.historyVersion) return;
            if (response.status === 401) {
                window.location.replace('login.html');
                return;
            }
            if (!response.ok) throw new Error('Could not load chat history');
            const data = await response.json();
            if (version !== this.historyVersion) return;
            if (older || !previousLast) this.hasOlder = data.has_more;
            document.getElementById('older-messages').classList.toggle('hidden', !this.hasOlder);
            if (older) {
                const panel = document.getElementById('chat-messages');
                const offsetFromBottom = panel.scrollHeight - panel.scrollTop;
                this.messages.unshift(...data.messages);
                this.displayAllMessages();
                panel.scrollTop = panel.scrollHeight - offsetFromBottom;
            } else if (data.messages.length || !previousLast) {
                this.messages.push(...data.messages);
                this.displayAllMessages();
            }
        } catch (error) {
            console.error(error);
        } finally {
            if (this.pendingHistory === version) this.pendingHistory = null;
        }
    }

    displayAllMessages() {
        const chatMessages = document.getElementById('chat-messages');
        if (!chatMessages) return;
        
        chatMessages.replaceChildren();
        
        if (this.messages.length === 0) {
            // Only show welcome message for general chat
            if (this.currentConversationId === null) {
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
            this.messages.forEach(message => this.displayMessage(message));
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
        
        this.historyVersion += 1;
        this.messages = [];
        this.hasOlder = false;
        document.getElementById('older-messages').classList.add('hidden');

        // Clear messages and load conversation-specific messages
        const chatMessages = document.getElementById('chat-messages');
        if (chatMessages) {
            chatMessages.replaceChildren();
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
                
                item.classList.toggle('hidden', !shouldShow);
            }
        });
    }

    async logout() {
        try {
            const response = await apiFetch('/api/logout', {method: 'POST'});
            if (!response.ok) throw new Error('Logout failed');
            window.location.replace('login.html');
        } catch {
            alert('Could not log out. Please try again.');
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

        usersList.replaceChildren();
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
                    <h4></h4>
                    <p></p>
                </div>
                <button class="start-chat-btn">
                    Start Chat
                </button>
            `;

            userItem.querySelector('h4').textContent = user.username;
            userItem.querySelector('p').textContent = user.full_name;
            userItem.querySelector('button').addEventListener('click', () => {
                this.startConversationWithUser(user.id, user.username);
            });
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
                <p></p>
            </div>
        `;
        usersList.querySelector('p').textContent = message;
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
            
            item.classList.toggle('hidden', !shouldShow);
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
                <h4></h4>
                <p></p>
            </div>
            <div class="conversation-time">Now</div>
        `;

        conversationItem.querySelector('h4').textContent = name;
        conversationItem.querySelector('p').textContent = description;
        conversationItem.addEventListener('click', () => this.switchConversation(conversationItem));
        conversations.appendChild(conversationItem);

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


}

// Initialize the chat manager
const chatManager = new ChatManager();
