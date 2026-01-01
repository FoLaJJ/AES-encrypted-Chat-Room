/**
 * 登录页面逻辑
 */

// 清除所有 sessionStorage（确保干净的状态）
sessionStorage.clear();

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    const loginForm = document.getElementById('loginForm');
    const errorDiv = document.getElementById('error');
    
    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('username').value;
        const password = document.getElementById('password').value;

        try {
            // 1. 获取登录挑战
            const challengeResponse = await fetch('/api/login_challenge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username })
            });
            const challengeData = await challengeResponse.json();
            
            if (!challengeData.success) {
                errorDiv.textContent = challengeData.message || '获取登录挑战失败';
                errorDiv.style.display = 'block';
                return;
            }
            
            const challenge = challengeData.challenge;
            
            // 2. 计算响应：SHA256(SHA256(password) + challenge)
            const passwordHash = CryptoUtils.hashPassword(password);
            const response = CryptoJS.SHA256(passwordHash + challenge).toString();
            
            // 3. 发送响应到服务器
            const loginResponse = await fetch('/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ 
                    username, 
                    response: response  // 发送挑战响应而不是密码哈希
                })
            });
            const data = await loginResponse.json();
            
            if (data.success) {
                // 4. 保存用户名
                sessionStorage.setItem('current_username', username);
                
                // 5. 保存盐值和版本号
                if (data.salt) {
                    sessionStorage.setItem('chatroom_salt', data.salt);
                    sessionStorage.setItem('chatroom_salt_version', data.salt_version);
                    
                    // 6. 使用原始密码+盐派生加密密钥（密码不存储）
                    const encryptionKey = CryptoUtils.deriveKey(password, data.salt);
                    sessionStorage.setItem('chatroom_encryption_key', encryptionKey);
                }
                
                // 跳转到聊天室
                window.location.href = '/';
            } else {
                errorDiv.textContent = data.message || '登录失败';
                errorDiv.style.display = 'block';
            }
        } catch (error) {
            errorDiv.textContent = '网络错误，请重试';
            errorDiv.style.display = 'block';
        }
    });
});
