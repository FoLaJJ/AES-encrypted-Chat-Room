# 聊天室（玩票性质，应急用，不适合长期运行）

## 具体加密

**端到端加密（E2EE）**设计

### 🔐 加密架构概览

```mermaid
flowchart LR
    subgraph 用户A [" 用户A (浏览器) "]
        A1[明文消息] --> A2[AES-256 加密]
    end
    
    subgraph 服务器 [" 服务器 "]
        S1[(只存储密文<br/>无法解密)]
    end
    
    subgraph 用户B [" 用户B (浏览器) "]
        B2[AES-256 解密] --> B1[明文消息]
    end
    
    A2 -->|密文| S1
    S1 -->|密文| B2
    
    K[("🔑 密钥派生<br/>PBKDF2(密码 + 盐值)")] -.->|相同密钥| A2
    K -.->|相同密钥| B2
```

### 🔑 密钥派生流程

```mermaid
flowchart TD
    A[🔐 房间密码<br/>用户输入] --> B[SHA-256 哈希]
    B --> C[PBKDF2-HMAC-SHA256<br/>10000次迭代 + 服务器盐值]
    C --> D[🔑 256位 AES 加密密钥]
    D --> E[存储在 sessionStorage<br/>页面关闭即销毁]
    
    style A fill:#ffcccc
    style D fill:#ccffcc
    style E fill:#ffffcc
```



### 🔒 登录认证流程（Challenge-Response）

为防止密码在网络传输中被截获，采用挑战-响应认证：

```mermaid
sequenceDiagram
    participant C as 👤 客户端
    participant S as 🖥️ 服务器
    
    C->>S: 1. 请求登录挑战 (用户名)
    S->>S: 生成随机挑战码 (32字节)
    S-->>C: 2. 返回挑战码 (60秒有效)
    
    C->>C: 3. 计算响应<br/>SHA256(SHA256(密码) + 挑战码)
    C->>S: 4. 发送响应
    
    S->>S: 5. 验证响应<br/>(相同算法计算期望值)
    
    alt 验证通过
        S-->>C: 6. 返回盐值，用于派生加密密钥
        C->>C: 7. PBKDF2 派生加密密钥
    else 验证失败
        S-->>C: 拒绝登录
    end
```



### 📝 消息加密流程

```mermaid
flowchart LR
    subgraph 发送消息
        direction LR
        M1[明文消息] --> M2[AES-256-CBC 加密] --> M3[Base64 编码] --> M4[发送到服务器]
    end
    
    subgraph 接收消息
        direction LR
        R1[服务器密文] --> R2[Base64 解码] --> R3[AES-256-CBC 解密] --> R4[显示明文]
    end
```

### 🖼️ 图片加密

图片同样采用端到端加密：

```mermaid
flowchart LR
    A[🖼️ 原始图片] --> B[Base64 编码] --> C[AES-256 加密] --> D[存储为 .enc 文件]
    
    style D fill:#ffcccc
```

> 服务器只存储加密后的二进制数据，无法查看图片内容

### 🛡️ HTTP 环境安全措施

即使在无 HTTPS 的环境下，系统仍提供多层保护：

| 安全措施 | 说明 |
|---------|------|
| Challenge-Response 认证 | 密码不直接传输，防止中间人截获 |
| 端到端加密 | 消息在客户端加密，服务器无法解密 |
| Session 绑定 | 绑定 IP + User-Agent，防止会话劫持 |
| HttpOnly Cookie | 防止 XSS 窃取会话 |
| CSP 策略 | 限制资源加载来源，防止注入攻击 |
| 管理员密码哈希传输 | 清空聊天等操作的密码也是哈希后传输 |

### 相关技术栈

| 组件 | 算法/技术 |
|-----|----------|
| 消息加密 | AES-256-CBC |
| 密钥派生 | PBKDF2-HMAC-SHA256 (10000 iterations) |
| 密码哈希 | SHA-256 |
| 随机数生成 | crypto.getRandomValues (浏览器) / secrets (Python) |
| 前端加密库 | CryptoJS 4.1.1 |
| 代码保护 | JavaScript Obfuscator (可选) |



## 快速开始

### 1. 配置环境变量

编辑 `.env` 配置文件，里面一定要修改密码，目前使用sqltie进行存储，如果对话量大的话请进行迁移。而且建议设置每日0:00重置。


### 2. 使用管理脚本

```bash
# 赋予执行权限
chmod +x manage.sh

# 初始化环境，自动安装后端虚拟环境，如果已有node环境会自动混淆js代码（可选）
# 如果想要混淆前端代码，请提前安装apt install nodejs npm
./manage.sh setup

# 启动应用
./manage.sh start

# 停止应用
./manage.sh stop

# 清空所有数据
./manage.sh clear
```

重新混淆：

```
# 1. 先恢复原始 JS 文件
./manage.sh restore-js

# 2. 重新混淆
./manage.sh obfuscate

# 3. 重启服务（让后端重新读取 manifest.json）
./manage.sh restart
```



## 截图展示

### 入口

![image-20251231135207100](./assets/image-20251231135207100.png)

### PC端页面

![image-20251231135303848](./assets/image-20251231135303848.png)



### 移动端页面

<img src="./assets/6fb9dd84553a019b1f8c15e4a0f0a92c.jpg" alt="6fb9dd84553a019b1f8c15e4a0f0a92c" style="zoom:25%;" />

手机端的样式也都OK

然后管理员密码可以设定清除所有记录的日期，可以设置每天0点清除所有消息。

如果遇到未解密的信息的话，重新刷新即可。

![image-20251231135526889](./assets/image-20251231135526889.png)

管理员密码可以单独设置规则。

并且有横幅显示





### 前端

会话存储除了用户名外加密

![image-20260101100911835](./assets/image-20260101100911835.png)



代码混淆

![image-20260101105415868](./assets/image-20260101105415868.png)





### 抓包

内容加密

![image-20260101105610854](./assets/image-20260101105610854.png)



### 数据库文件

存储密文

![image-20260101105814071](./assets/image-20260101105814071.png)



服务器上的图片也是加密后以.enc的文件进行存储

![image-20260101105924232](./assets/image-20260101105924232.png)
