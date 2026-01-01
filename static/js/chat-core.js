/**
 * 聊天室核心功能模块
 * 包含加密、解密、密钥管理等核心功能
 */

// 全局变量（不再存储明文密码）
let ENCRYPTION_KEY = sessionStorage.getItem('chatroom_encryption_key');
let SALT_VERSION = sessionStorage.getItem('chatroom_salt_version');
let socket = null;  // WebSocket 连接，由 chat-socket.js 初始化
let isRedirecting = false;  // 防止重复重定向
let notifyModalCallback = null;  // 模态框回调函数

/**
 * 显示通知模态框（替代 alert）
 * @param {string} message - 消息内容
 * @param {string} type - 类型：'warning', 'error', 'success', 'info'
 * @param {string} title - 标题
 * @param {function} callback - 点击确定后的回调函数
 */
function showNotifyModal(message, type = 'warning', title = '提示', callback = null) {
    const modal = document.getElementById('notifyModal');
    const iconEl = document.getElementById('notifyModalIcon');
    const titleEl = document.getElementById('notifyModalTitle');
    const messageEl = document.getElementById('notifyModalMessage');
    
    // 设置图标
    const icons = {
        'warning': '⚠️',
        'error': '❌',
        'success': '✅',
        'info': 'ℹ️'
    };
    iconEl.textContent = icons[type] || '⚠️';
    iconEl.className = 'notify-modal-icon ' + type;
    
    // 设置标题和消息
    titleEl.textContent = title;
    messageEl.textContent = message;
    
    // 保存回调
    notifyModalCallback = callback;
    
    // 显示模态框
    modal.classList.add('show');
    
    // 防止背景滚动
    document.body.style.overflow = 'hidden';
}

/**
 * 关闭通知模态框
 */
function closeNotifyModal() {
    const modal = document.getElementById('notifyModal');
    modal.classList.remove('show');
    document.body.style.overflow = '';
    
    // 执行回调
    if (notifyModalCallback) {
        const callback = notifyModalCallback;
        notifyModalCallback = null;
        callback();
    }
}

/**
 * 强制重定向到登录页（清理所有资源）
 */
function forceRedirectToLogin(message) {
    // 如果已经在重定向，直接返回
    if (isRedirecting || sessionStorage.getItem('is_redirecting') === 'true') {
        return;
    }
    
    // 设置重定向标志
    isRedirecting = true;
    sessionStorage.setItem('is_redirecting', 'true');
    
    // 停止所有定时器和事件监听
    if (typeof stopAllTimersAndListeners === 'function') {
        stopAllTimersAndListeners();
    }
    if (typeof removeAllEventListeners === 'function') {
        removeAllEventListeners();
    }
    
    // 清除 sessionStorage（除了重定向标志）
    const redirectFlag = sessionStorage.getItem('is_redirecting');
    sessionStorage.clear();
    sessionStorage.setItem('is_redirecting', redirectFlag);
    
    // 显示提示消息（使用模态框）
    if (message) {
        // 检查模态框元素是否存在
        const modal = document.getElementById('notifyModal');
        if (modal) {
            showNotifyModal(message, 'warning', '会话已失效', () => {
                window.location.replace('/logout');
            });
            return; // 等待用户点击确定
        }
    }
    
    // 如果没有消息或模态框不存在，直接重定向
    window.location.replace('/logout');
    
    // 抛出异常，确保后续代码不会执行
    throw new Error('Redirecting to logout');
}

/**
 * 检查密钥是否有效
 */
async function checkKeyValidity() {
    // 检查是否正在重定向（使用 sessionStorage 持久化标志）
    if (sessionStorage.getItem('is_redirecting') === 'true') {
        return false;
    }
    
    // 如果正在重定向，不要再次检查
    if (isRedirecting) {
        return false;
    }
    
    try {
        const response = await fetch('/api/get_key');
        
        // 如果返回 401，说明 session 失效或密码已更改，需要重新登录
        if (response.status === 401) {
            const data = await response.json().catch(() => ({}));
            const message = data.error === 'password_changed' 
                ? '聊天室密码已更改，请重新登录' 
                : null;
            forceRedirectToLogin(message);
            return false;
        }
        
        if (!response.ok) {
            forceRedirectToLogin(null);
            return false;
        }
        
        const data = await response.json();
        
        if (data.salt && data.salt_version) {
            // 保存用户名
            if (data.username) {
                sessionStorage.setItem('current_username', data.username);
            }
            
            // 检查盐值版本是否匹配
            if (SALT_VERSION && SALT_VERSION !== data.salt_version) {
                forceRedirectToLogin('服务器已重启或密码已更改，请重新登录');
                return false;
            }
            
            // 如果没有密钥，说明用户刷新了页面或 sessionStorage 被清空
            // 这种情况下，需要重新登录
            if (!ENCRYPTION_KEY) {
                // 只在聊天室页面才重定向
                if (window.location.pathname === '/' || window.location.pathname === '/index.html') {
                    forceRedirectToLogin('会话已过期，请重新登录');
                }
                return false;
            }
            
            // 注意：不再存储明文密码，无法重新派生密钥
            // 如果盐值版本变化，用户需要重新登录（上面已处理）
            
            // 更新盐值和版本号
            sessionStorage.setItem('chatroom_salt', data.salt);
            sessionStorage.setItem('chatroom_salt_version', data.salt_version);
            SALT_VERSION = data.salt_version;
            
            return true;
        } else {
            forceRedirectToLogin(null);
            return false;
        }
    } catch (error) {
        // 网络错误 - 不要立即重定向，可能只是暂时的网络问题
        console.error('密钥验证失败:', error);
        return false;
    }
}

/**
 * 加密消息
 */
function encrypt(text) {
    if (!ENCRYPTION_KEY) {
        throw new Error('加密密钥未加载');
    }
    return CryptoUtils.encrypt(text, ENCRYPTION_KEY);
}

/**
 * 解密消息
 */
function decrypt(ciphertext) {
    if (!ENCRYPTION_KEY) {
        return '[无法解密的消息]';
    }
    return CryptoUtils.decrypt(ciphertext, ENCRYPTION_KEY);
}

/**
 * 获取当前登录用户名
 */
function getCurrentUsername() {
    return sessionStorage.getItem('current_username') || '';
}

/**
 * 退出登录
 */
function logout() {
    window.location.href = '/logout';
}
