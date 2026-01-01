/**
 * UI 相关功能模块
 * 包含消息显示、emoji选择器、图片预览等
 */

// 图片预览相关变量
let selectedImageFile = null;

/**
 * 安全的URL链接化：创建DOM元素而不是HTML字符串
 */
function linkifyContent(text) {
    if (!text) return document.createTextNode('');
    
    const urlRegex = /(https?:\/\/[^\s]+)/g;
    const fragment = document.createDocumentFragment();
    let lastIndex = 0;
    let match;
    
    while ((match = urlRegex.exec(text)) !== null) {
        // 添加URL之前的文本
        if (match.index > lastIndex) {
            fragment.appendChild(document.createTextNode(text.substring(lastIndex, match.index)));
        }
        
        // 创建链接元素
        const link = document.createElement('a');
        link.href = match[0];
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = match[0]; // 使用textContent防止XSS
        fragment.appendChild(link);
        
        lastIndex = match.index + match[0].length;
    }
    
    // 添加剩余的文本
    if (lastIndex < text.length) {
        fragment.appendChild(document.createTextNode(text.substring(lastIndex)));
    }
    
    return fragment;
}

/**
 * 添加消息到聊天区域
 */
function addMessage(username, content, timestamp, type = 'text') {
    const messagesDiv = document.getElementById('messages');
    const messageDiv = document.createElement('div');
    
    // 判断是否是自己的消息
    const currentUser = getCurrentUsername();
    const isOwnMessage = username === currentUser;
    messageDiv.className = isOwnMessage ? 'message own' : 'message other';
    
    // 创建消息头部（移除颜色，只加粗）
    const headerDiv = document.createElement('div');
    headerDiv.className = 'message-header';
    
    // 创建用户名标签（只加粗，不加背景色）
    const usernameSpan = document.createElement('span');
    usernameSpan.className = 'username-text';
    usernameSpan.textContent = username;
    usernameSpan.style.fontWeight = '700';
    
    headerDiv.appendChild(usernameSpan);
    
    // 创建消息内容
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    
    if (type === 'image') {
        // 图片消息：检查是否是有效的 Base64 图片数据
        if (content && content.startsWith('data:image/')) {
            const img = document.createElement('img');
            img.src = content;
            img.alt = '图片';
            img.onclick = () => openImageViewer(content);
            contentDiv.appendChild(img);
        } else {
            // 无效的图片数据，显示占位符
            contentDiv.textContent = '[无法显示的图片]';
        }
    } else {
        // 检查内容是否为空
        if (!content || content.trim() === '') {
            return; // 不显示空消息
        }
        // 文本消息：使用安全的链接化函数
        contentDiv.appendChild(linkifyContent(content));
    }
    
    // 创建时间戳
    const timeDiv = document.createElement('div');
    timeDiv.className = 'message-time';
    timeDiv.textContent = timestamp;
    
    // 组装消息
    messageDiv.appendChild(headerDiv);
    messageDiv.appendChild(contentDiv);
    messageDiv.appendChild(timeDiv);
    
    messagesDiv.appendChild(messageDiv);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

/**
 * 添加系统消息
 */
function addSystemMessage(message, timestamp) {
    const messagesDiv = document.getElementById('messages');
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message system';
    
    // 创建消息内容
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = message; // 使用textContent防止XSS
    
    // 创建时间戳
    const timeDiv = document.createElement('div');
    timeDiv.className = 'message-time';
    timeDiv.textContent = timestamp; // 使用textContent防止XSS
    
    // 组装消息
    messageDiv.appendChild(contentDiv);
    messageDiv.appendChild(timeDiv);
    
    messagesDiv.appendChild(messageDiv);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

/**
 * 初始化emoji选择器
 */
function initEmojiPicker() {
    const emojiGrid = document.querySelector('.emoji-grid');
    emojis.forEach(emoji => {
        const span = document.createElement('span');
        span.className = 'emoji-item';
        span.textContent = emoji;
        span.onclick = () => insertEmoji(emoji);
        emojiGrid.appendChild(span);
    });
}

/**
 * 切换emoji选择器显示
 */
function toggleEmojiPicker() {
    const picker = document.getElementById('emojiPicker');
    picker.style.display = picker.style.display === 'none' ? 'block' : 'none';
}

/**
 * 插入emoji到输入框
 */
function insertEmoji(emoji) {
    const input = document.getElementById('messageInput');
    const start = input.selectionStart;
    const end = input.selectionEnd;
    const text = input.value;
    
    input.value = text.substring(0, start) + emoji + text.substring(end);
    input.focus();
    
    // 设置光标位置
    const newPos = start + emoji.length;
    input.setSelectionRange(newPos, newPos);
    
    // 关闭emoji选择器
    document.getElementById('emojiPicker').style.display = 'none';
}

/**
 * 图片查看器功能
 */
function openImageViewer(imageSrc) {
    const modal = document.getElementById('imageViewerModal');
    const viewerImage = document.getElementById('viewerImage');
    viewerImage.src = imageSrc;
    modal.classList.add('show');
    // 防止背景滚动
    document.body.style.overflow = 'hidden';
}

function closeImageViewer() {
    const modal = document.getElementById('imageViewerModal');
    modal.classList.remove('show');
    // 恢复背景滚动
    document.body.style.overflow = '';
}

/**
 * 图片上传预览
 */
function initImageUpload() {
    document.getElementById('imageInput').addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            // 检查文件大小（限制5MB）
            if (file.size > 5 * 1024 * 1024) {
                showNotifyModal('图片太大，请选择小于5MB的图片', 'warning', '文件过大');
                e.target.value = '';
                return;
            }
            
            // 保存文件并显示预览
            selectedImageFile = file;
            const reader = new FileReader();
            reader.onload = (event) => {
                const preview = document.getElementById('imagePreview');
                const container = document.getElementById('imagePreviewContainer');
                preview.src = event.target.result;
                container.classList.add('show');
            };
            reader.readAsDataURL(file);
            e.target.value = '';
        }
    });
}

/**
 * 取消图片上传
 */
function cancelImageUpload() {
    selectedImageFile = null;
    const container = document.getElementById('imagePreviewContainer');
    container.classList.remove('show');
    document.getElementById('imagePreview').src = '';
}
