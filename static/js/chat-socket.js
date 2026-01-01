/**
 * WebSocket 连接和事件处理模块
 */

// 全局变量：保存定时器ID，以便清除
let keyValidityCheckInterval = null;

/**
 * 初始化 WebSocket 连接
 */
function initializeWebSocket() {
    socket = io({
        transports: ['websocket', 'polling'],
        upgrade: true,
        rememberUpgrade: true
    });
    
    setupSocketListeners();
}

/**
 * 设置 WebSocket 事件监听器
 */
function setupSocketListeners() {
    socket.on('connect', () => {
        // WebSocket 连接成功后，立即检查密钥有效性
        // 这样可以在服务器重启后立即检测到密码更改
        checkKeyValidity();
    });
    
    socket.on('connect_error', () => {
        // WebSocket 连接错误，可能是密码已更改导致连接被拒绝
        // 立即检查密钥有效性
        checkKeyValidity();
    });
    
    socket.on('disconnect', (reason) => {
        // 如果是服务器主动断开或传输关闭，立即检查
        if (reason === 'io server disconnect' || reason === 'transport close') {
            // 延迟一点检查，避免服务器重启过程中的误判
            setTimeout(() => {
                if (!isRedirecting && sessionStorage.getItem('is_redirecting') !== 'true') {
                    checkKeyValidity();
                }
            }, 1000);
        }
    });
    
    socket.on('error', () => {
        // 不弹窗，不处理
    });
    
    socket.on('user_list', (users) => {
        const userList = document.getElementById('userList');
        const userCount = document.getElementById('userCount');
        
        // 使用 DocumentFragment 批量更新 DOM，减少重绘
        const fragment = document.createDocumentFragment();
        users.forEach(user => {
            const li = document.createElement('li');
            li.textContent = user;
            fragment.appendChild(li);
        });
        
        userList.innerHTML = '';
        userList.appendChild(fragment);
        userCount.textContent = users.length;
    });

    socket.on('system_message', (data) => {
        addSystemMessage(data.message, data.timestamp);
    });
    
    socket.on('receive_message', (data) => {
        if (data.type === 'image') {
            // 图片消息：解密图片数据
            const decryptedImage = CryptoUtils.decryptImage(data.content, ENCRYPTION_KEY);
            if (decryptedImage) {
                addMessage(data.username, decryptedImage, data.timestamp, data.type);
            } else {
                // 解密失败，显示占位符
                addMessage(data.username, '[无法解密的图片]', data.timestamp, 'text');
            }
        } else {
            // 文本消息：服务器发来的是加密内容，需要解密
            const decrypted = decrypt(data.content);
            addMessage(data.username, decrypted, data.timestamp, data.type);
        }
    });
    
    socket.on('clear_messages', () => {
        // 收到服务器广播的清空消息事件
        document.getElementById('messages').innerHTML = '';
        addSystemMessage('管理员已清空所有聊天记录', new Date().toLocaleTimeString('zh-CN', {hour: '2-digit', minute: '2-digit', second: '2-digit'}));
    });
    
    // 定期检查密钥有效性（每60秒）
    keyValidityCheckInterval = setInterval(() => {
        // 如果正在重定向，立即停止定时器
        if (sessionStorage.getItem('is_redirecting') === 'true') {
            stopAllTimersAndListeners();
            return;
        }
        checkKeyValidity();
    }, 60000);
}

/**
 * 停止所有定时器和事件监听
 */
function stopAllTimersAndListeners() {
    // 清除定时器
    if (keyValidityCheckInterval) {
        clearInterval(keyValidityCheckInterval);
        keyValidityCheckInterval = null;
    }
    
    // 断开 WebSocket（不触发任何事件）
    if (socket) {
        socket.off();  // 移除所有事件监听器
        socket.disconnect();
        socket = null;
    }
}

/**
 * 发送消息
 */
async function sendMessage() {
    // 如果有选中的图片，发送加密图片
    if (selectedImageFile) {
        const reader = new FileReader();
        reader.onload = (event) => {
            const base64Image = event.target.result;
            
            // 加密图片数据
            if (!ENCRYPTION_KEY) {
                showNotifyModal('加密密钥未加载，无法发送图片', 'error', '发送失败');
                return;
            }
            
            const encryptedImage = CryptoUtils.encryptImage(base64Image, ENCRYPTION_KEY);
            
            socket.emit('send_message', {
                encrypted_content: encryptedImage,
                type: 'image'
            });
            cancelImageUpload();
        };
        reader.readAsDataURL(selectedImageFile);
        return;
    }
    
    // 否则发送文本消息
    const input = document.getElementById('messageInput');
    const message = input.value.trim();
    
    if (!message) return;
    
    // 发送前检查密钥是否有效
    if (!ENCRYPTION_KEY || !SALT_VERSION) {
        const isValid = await checkKeyValidity();
        if (!isValid) {
            return; // 密钥无效，已跳转登录页
        }
    }
    
    try {
        const encrypted = encrypt(message);
        socket.emit('send_message', {
            encrypted_content: encrypted,
            type: 'text'
        });
        input.value = '';
    } catch (error) {
        showNotifyModal('消息发送失败，请重试', 'error', '发送失败');
    }
}
