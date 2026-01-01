/**
 * 加密工具模块
 * 提供密码哈希、密钥派生、加密解密等功能
 */

const CryptoUtils = {
    /**
     * 计算密码的 SHA256 哈希（用于服务器验证）
     * @param {string} password - 原始密码
     * @returns {string} 密码哈希（hex格式）
     */
    hashPassword(password) {
        return CryptoJS.SHA256(password).toString();
    },

    /**
     * 使用 PBKDF2 从密码和盐派生加密密钥
     * @param {string} password - 原始密码
     * @param {string} salt - 服务器提供的盐值
     * @returns {string} 派生的加密密钥
     */
    deriveKey(password, salt) {
        return CryptoJS.PBKDF2(password, salt, {
            keySize: 256/32,      // 256位密钥
            iterations: 100000    // 迭代次数（与服务器一致）
        }).toString();
    },

    /**
     * 使用 AES 加密消息
     * @param {string} message - 明文消息
     * @param {string} key - 加密密钥
     * @returns {string} 密文
     */
    encrypt(message, key) {
        return CryptoJS.AES.encrypt(message, key).toString();
    },

    /**
     * 使用 AES 解密消息
     * @param {string} ciphertext - 密文
     * @param {string} key - 解密密钥
     * @returns {string} 明文消息，解密失败返回错误提示
     */
    decrypt(ciphertext, key) {
        try {
            const bytes = CryptoJS.AES.decrypt(ciphertext, key);
            const decrypted = bytes.toString(CryptoJS.enc.Utf8);
            return decrypted || '[无法解密的消息]';
        } catch (e) {
            return '[无法解密的消息]';
        }
    },

    /**
     * 加密图片（Base64 数据）
     * @param {string} base64Image - Base64 编码的图片数据
     * @param {string} key - 加密密钥
     * @returns {string} 加密后的图片数据
     */
    encryptImage(base64Image, key) {
        // 直接加密整个 Base64 字符串
        return CryptoJS.AES.encrypt(base64Image, key).toString();
    },

    /**
     * 解密图片
     * @param {string} encryptedImage - 加密的图片数据
     * @param {string} key - 解密密钥
     * @returns {string} Base64 编码的图片数据，解密失败返回 null
     */
    decryptImage(encryptedImage, key) {
        try {
            const bytes = CryptoJS.AES.decrypt(encryptedImage, key);
            const decrypted = bytes.toString(CryptoJS.enc.Utf8);
            // 验证是否是有效的 Base64 图片数据
            if (decrypted && decrypted.startsWith('data:image/')) {
                return decrypted;
            }
            return null;
        } catch (e) {
            return null;
        }
    },

    /**
     * 生成随机字符串（用于测试）
     * @param {number} length - 字符串长度
     * @returns {string} 随机字符串
     */
    randomString(length) {
        const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
        let result = '';
        for (let i = 0; i < length; i++) {
            result += chars.charAt(Math.floor(Math.random() * chars.length));
        }
        return result;
    }
};

// 导出（如果使用模块化）
if (typeof module !== 'undefined' && module.exports) {
    module.exports = CryptoUtils;
}
