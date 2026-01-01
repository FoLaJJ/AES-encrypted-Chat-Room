/**
 * 初始化和启动逻辑模块
 */

// 全局变量：保存事件监听器引用，以便移除
let visibilityChangeHandler = null;
let focusHandler = null;

// ========== 立即执行的检查（在页面加载之前） ==========
(function() {
    // 如果正在重定向，立即停止
    if (sessionStorage.getItem('is_redirecting') === 'true') {
        // 重定向到 /logout 清除后端 session
        window.location.replace('/logout');
        throw new Error('Redirecting to logout');
    }
    
    // 如果在登录页面，不执行任何操作
    if (window.location.pathname === '/login') {
        return;
    }
    
    // 检查是否有必要的数据（只检查加密密钥，不再存储明文密码）
    const hasKey = sessionStorage.getItem('chatroom_encryption_key');
    
    // 如果没有密钥，立即重定向
    if (!hasKey) {
        sessionStorage.setItem('is_redirecting', 'true');
        sessionStorage.clear();
        sessionStorage.setItem('is_redirecting', 'true');
        // 重定向到 /logout 清除后端 session
        window.location.replace('/logout');
        throw new Error('Redirecting to logout - missing credentials');
    }
})();

/**
 * 页面加载时的初始化
 */
async function initializePage() {
    // 检查是否正在重定向
    if (sessionStorage.getItem('is_redirecting') === 'true') {
        // 正在重定向，不执行初始化
        window.location.replace('/login');
        return;
    }
    
    // 只在聊天室页面才进行初始化
    // 登录页面不需要这些功能
    if (window.location.pathname === '/login') {
        return;
    }
    
    // 检查密钥有效性（阻塞式）
    const isValid = await checkKeyValidity();
    if (!isValid) {
        // 如果密钥无效，已经跳转到登录页，不继续执行
        return;
    }
    
    // 密钥有效，初始化 WebSocket 连接
    initializeWebSocket();
    
    // 初始化 emoji 选择器
    initEmojiPicker();
    
    // 初始化图片上传
    initImageUpload();
    
    // 加载定时清空横幅
    loadScheduleBanner();
    
    // 获取历史消息
    await loadHistoryMessages();
    
    // 设置事件监听器
    setupEventListeners();
}

/**
 * 加载历史消息
 */
async function loadHistoryMessages() {
    try {
        const response = await fetch('/api/history');
        const data = await response.json();
        if (data.messages) {
            data.messages.forEach(msg => {
                if (msg.message_type === 'image') {
                    // 图片消息：解密图片数据
                    const decryptedImage = CryptoUtils.decryptImage(msg.content, ENCRYPTION_KEY);
                    if (decryptedImage) {
                        addMessage(msg.username, decryptedImage, msg.timestamp, msg.message_type);
                    } else {
                        // 解密失败，显示占位符
                        addMessage(msg.username, '[无法解密的图片]', msg.timestamp, 'text');
                    }
                } else {
                    // 文本消息：尝试解密
                    const decrypted = decrypt(msg.content);
                    addMessage(msg.username, decrypted, msg.timestamp, msg.message_type);
                }
            });
        }
    } catch (error) {
        // 静默失败
    }
}

/**
 * 设置事件监听器
 */
function setupEventListeners() {
    // 监听页面可见性变化（用户切换标签页回来时检查密钥）
    visibilityChangeHandler = () => {
        // 如果正在重定向，立即停止所有操作
        if (sessionStorage.getItem('is_redirecting') === 'true') {
            removeAllEventListeners();
            return;
        }
        if (!document.hidden) {
            checkKeyValidity();
        }
    };
    document.addEventListener('visibilitychange', visibilityChangeHandler);
    
    // 监听页面获得焦点（用户点击窗口时检查密钥）
    focusHandler = () => {
        // 如果正在重定向，立即停止所有操作
        if (sessionStorage.getItem('is_redirecting') === 'true') {
            removeAllEventListeners();
            return;
        }
        checkKeyValidity();
    };
    window.addEventListener('focus', focusHandler);
    
    // 消息输入框回车发送
    document.getElementById('messageInput').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            sendMessage();
        }
    });
    
    // 点击其他地方关闭emoji选择器
    document.addEventListener('click', (e) => {
        const picker = document.getElementById('emojiPicker');
        const emojiBtn = document.querySelector('.emoji-btn');
        if (picker.style.display === 'block' && 
            !picker.contains(e.target) && 
            e.target !== emojiBtn) {
            picker.style.display = 'none';
        }
    });
    
    // ESC键关闭模态框
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeImageViewer();
            closeClearModal();
        }
    });
    
    // 监听定时类型选择
    const scheduleTypeSelect = document.getElementById('scheduleTypeSelect');
    if (scheduleTypeSelect) {
        scheduleTypeSelect.addEventListener('change', (e) => {
            const dailyTimeGroup = document.getElementById('dailyTimeGroup');
            const onceTimeGroup = document.getElementById('onceTimeGroup');
            
            dailyTimeGroup.style.display = 'none';
            onceTimeGroup.style.display = 'none';
            
            if (e.target.value === 'daily') {
                dailyTimeGroup.style.display = 'block';
            } else if (e.target.value === 'once') {
                onceTimeGroup.style.display = 'block';
            }
        });
    }
}

/**
 * 移除所有事件监听器
 */
function removeAllEventListeners() {
    if (visibilityChangeHandler) {
        document.removeEventListener('visibilitychange', visibilityChangeHandler);
        visibilityChangeHandler = null;
    }
    
    if (focusHandler) {
        window.removeEventListener('focus', focusHandler);
        focusHandler = null;
    }
}

// 页面加载完成后初始化
window.addEventListener('load', initializePage);
