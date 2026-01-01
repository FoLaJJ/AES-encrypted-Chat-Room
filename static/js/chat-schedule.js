/**
 * 定时清空相关功能模块
 */

/**
 * 打开清空聊天记录模态框
 */
function clearChat() {
    const modal = document.getElementById('clearModal');
    const input = document.getElementById('adminPasswordInput');
    const message = document.getElementById('clearModalMessage');
    
    input.value = '';
    message.textContent = '';
    message.className = 'clear-modal-message';
    
    // 切换到手动清空标签页
    switchClearTab('manual');
    
    // 加载定时清空配置
    loadScheduleConfig();
    
    modal.classList.add('show');
    
    // 自动聚焦到输入框
    setTimeout(() => input.focus(), 100);
}

/**
 * 关闭清空聊天记录模态框
 */
function closeClearModal() {
    const modal = document.getElementById('clearModal');
    modal.classList.remove('show');
}

/**
 * 切换清空标签页
 */
function switchClearTab(tab) {
    const manualTab = document.getElementById('manualClearTab');
    const scheduleTab = document.getElementById('scheduleClearTab');
    const tabs = document.querySelectorAll('.clear-modal-tab');
    
    if (tab === 'manual') {
        manualTab.style.display = 'block';
        scheduleTab.style.display = 'none';
        tabs[0].classList.add('active');
        tabs[1].classList.remove('active');
    } else {
        manualTab.style.display = 'none';
        scheduleTab.style.display = 'block';
        tabs[0].classList.remove('active');
        tabs[1].classList.add('active');
        loadScheduleConfig();
    }
}

/**
 * 确认清空聊天记录
 */
async function confirmClearChat() {
    const input = document.getElementById('adminPasswordInput');
    const message = document.getElementById('clearModalMessage');
    const adminPassword = input.value.trim();
    
    if (!adminPassword) {
        message.textContent = '请输入管理员密码';
        message.className = 'clear-modal-message error';
        return;
    }
    
    try {
        // 哈希管理员密码后再发送
        const adminPasswordHash = CryptoUtils.hashPassword(adminPassword);
        
        const response = await fetch('/api/clear', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ admin_password: adminPasswordHash })
        });
        const data = await response.json();
        
        if (data.success) {
            // 密码正确，清空成功
            message.textContent = '✅ ' + data.message;
            message.className = 'clear-modal-message success';
            
            // 1.5秒后关闭模态框
            setTimeout(() => {
                closeClearModal();
            }, 1500);
        } else {
            // 密码错误
            message.textContent = '❌ ' + data.message;
            message.className = 'clear-modal-message error';
            input.value = '';
            input.focus();
        }
    } catch (error) {
        message.textContent = '❌ 清空失败，请重试';
        message.className = 'clear-modal-message error';
    }
}

/**
 * 加载定时清空配置
 */
async function loadScheduleConfig() {
    try {
        const response = await fetch('/api/schedule/status');
        const data = await response.json();
        
        const statusText = document.getElementById('scheduleStatusText');
        const nextTimeInfo = document.getElementById('scheduleNextTimeInfo');
        const nextTime = document.getElementById('scheduleNextTime');
        
        if (data.enabled) {
            if (data.type === 'daily') {
                statusText.textContent = `已启用（每天 ${data.time} 清空）`;
                statusText.className = 'schedule-value enabled';
            } else if (data.type === 'once') {
                statusText.textContent = `已启用（指定时间清空）`;
                statusText.className = 'schedule-value enabled';
            }
            
            if (data.next_run) {
                nextTimeInfo.style.display = 'flex';
                nextTime.textContent = data.next_run;
            } else {
                nextTimeInfo.style.display = 'none';
            }
        } else {
            statusText.textContent = '未启用';
            statusText.className = 'schedule-value disabled';
            nextTimeInfo.style.display = 'none';
        }
        
        // 设置表单默认值
        const scheduleTypeSelect = document.getElementById('scheduleTypeSelect');
        const dailyTimeGroup = document.getElementById('dailyTimeGroup');
        const onceTimeGroup = document.getElementById('onceTimeGroup');
        
        dailyTimeGroup.style.display = 'none';
        onceTimeGroup.style.display = 'none';
        
        if (data.enabled) {
            if (data.type === 'daily') {
                scheduleTypeSelect.value = 'daily';
                dailyTimeGroup.style.display = 'block';
                document.getElementById('dailyTime').value = data.time || '00:00';
            } else if (data.type === 'once') {
                scheduleTypeSelect.value = 'once';
                onceTimeGroup.style.display = 'block';
                if (data.datetime) {
                    document.getElementById('onceDateTime').value = data.datetime;
                }
            }
        } else {
            scheduleTypeSelect.value = 'disabled';
        }
    } catch (error) {
        document.getElementById('scheduleStatusText').textContent = '加载失败';
    }
}

/**
 * 保存定时清空配置
 */
async function saveScheduleConfig() {
    const password = document.getElementById('scheduleAdminPassword').value.trim();
    const message = document.getElementById('scheduleModalMessage');
    
    if (!password) {
        message.textContent = '请输入管理员密码';
        message.className = 'clear-modal-message error';
        return;
    }
    
    const scheduleType = document.getElementById('scheduleTypeSelect').value;
    
    // 哈希管理员密码后再发送
    const adminPasswordHash = CryptoUtils.hashPassword(password);
    
    let config = {
        admin_password: adminPasswordHash,
        enabled: scheduleType !== 'disabled'
    };
    
    if (scheduleType === 'daily') {
        const time = document.getElementById('dailyTime').value;
        if (!time) {
            message.textContent = '请选择每天清空的时间';
            message.className = 'clear-modal-message error';
            return;
        }
        config.type = 'daily';
        config.time = time;
    } else if (scheduleType === 'once') {
        const datetime = document.getElementById('onceDateTime').value;
        if (!datetime) {
            message.textContent = '请选择清空的时间';
            message.className = 'clear-modal-message error';
            return;
        }
        
        // 检查时间是否在未来
        const selectedTime = new Date(datetime);
        if (selectedTime <= new Date()) {
            message.textContent = '清空时间必须在未来';
            message.className = 'clear-modal-message error';
            return;
        }
        
        config.type = 'once';
        config.datetime = datetime;
    }
    
    try {
        const response = await fetch('/api/schedule/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(config)
        });
        const data = await response.json();
        
        if (data.success) {
            message.textContent = '✅ ' + data.message;
            message.className = 'clear-modal-message success';
            
            // 清空密码
            document.getElementById('scheduleAdminPassword').value = '';
            
            // 1秒后关闭模态框并刷新横幅
            setTimeout(() => {
                closeClearModal();
                loadScheduleBanner();
            }, 1000);
        } else {
            message.textContent = '❌ ' + data.message;
            message.className = 'clear-modal-message error';
            document.getElementById('scheduleAdminPassword').value = '';
        }
    } catch (error) {
        message.textContent = '❌ 保存失败，请重试';
        message.className = 'clear-modal-message error';
    }
}

/**
 * 加载定时清空横幅
 */
async function loadScheduleBanner() {
    try {
        const response = await fetch('/api/schedule/status');
        const data = await response.json();
        
        const banner = document.getElementById('scheduleBanner');
        const bannerText = document.getElementById('scheduleBannerText');
        
        if (data.enabled && data.next_run) {
            let text = '';
            if (data.type === 'daily') {
                text = `本聊天室设置了定时清空：每天 ${data.time} 自动清空所有消息`;
            } else if (data.type === 'once') {
                text = `本聊天室设置了定时清空：将于 ${data.next_run} 自动清空所有消息`;
            }
            
            bannerText.textContent = text;
            banner.style.display = 'flex';
        } else {
            banner.style.display = 'none';
        }
    } catch (error) {
        // 静默失败
    }
}
