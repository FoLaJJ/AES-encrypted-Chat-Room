/**
 * JavaScript 混淆脚本
 * 功能：合并所有 JS 文件为一个，然后混淆，使用哈希文件名
 */

const JavaScriptObfuscator = require('javascript-obfuscator');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

// 聊天室页面的 JS 文件（按依赖顺序）
const chatFiles = [
    'static/js/crypto-utils.js',
    'static/js/emojis.js',
    'static/js/chat-core.js',
    'static/js/chat-ui.js',
    'static/js/chat-socket.js',
    'static/js/chat-schedule.js',
    'static/js/chat-init.js'
];

// 登录页面的 JS 文件（包含 crypto-utils）
const loginFiles = [
    'static/js/crypto-utils.js',
    'static/js/login.js'
];

// 混淆配置（高强度）
const obfuscatorOptions = {
    compact: true,
    controlFlowFlattening: true,
    controlFlowFlatteningThreshold: 0.7,
    deadCodeInjection: true,
    deadCodeInjectionThreshold: 0.3,
    debugProtection: false,
    disableConsoleOutput: false,
    identifierNamesGenerator: 'hexadecimal',
    log: false,
    numbersToExpressions: true,
    renameGlobals: false,
    selfDefending: true,
    simplify: true,
    splitStrings: true,
    splitStringsChunkLength: 5,
    stringArray: true,
    stringArrayCallsTransform: true,
    stringArrayCallsTransformThreshold: 0.7,
    stringArrayEncoding: ['base64', 'rc4'],
    stringArrayIndexShift: true,
    stringArrayRotate: true,
    stringArrayShuffle: true,
    stringArrayWrappersCount: 2,
    stringArrayWrappersChainedCalls: true,
    stringArrayWrappersParametersMaxCount: 4,
    stringArrayWrappersType: 'function',
    stringArrayThreshold: 0.8,
    transformObjectKeys: true,
    unicodeEscapeSequence: false
};

const backupDir = 'static/js/backup';
const distDir = 'static/js/dist';

// 生成短哈希
function generateHash(content) {
    return crypto.createHash('md5').update(content).digest('hex').substring(0, 8);
}

// 合并文件
function mergeFiles(files) {
    let merged = '';
    files.forEach(file => {
        if (fs.existsSync(file)) {
            const content = fs.readFileSync(file, 'utf8');
            merged += `\n/* ${path.basename(file)} */\n${content}\n`;
        }
    });
    return merged;
}

// 备份原始文件
function backupFiles(files) {
    if (!fs.existsSync(backupDir)) {
        fs.mkdirSync(backupDir, { recursive: true });
    }
    files.forEach(file => {
        if (fs.existsSync(file)) {
            const fileName = path.basename(file);
            const content = fs.readFileSync(file, 'utf8');
            fs.writeFileSync(path.join(backupDir, fileName), content);
        }
    });
}

// 主函数
function main() {
    console.log('🔒 开始混淆 JavaScript 文件...\n');
    
    // 创建目录
    if (!fs.existsSync(distDir)) {
        fs.mkdirSync(distDir, { recursive: true });
    }
    
    // 备份所有原始文件
    backupFiles([...chatFiles, ...loginFiles]);
    console.log(`📁 原始文件已备份到: ${backupDir}\n`);
    
    // 处理聊天室 JS
    console.log('📦 合并聊天室 JS 文件...');
    const chatMerged = mergeFiles(chatFiles);
    const chatHash = generateHash(chatMerged);
    const chatFileName = `app.${chatHash}.js`;
    
    console.log('🔐 混淆聊天室代码...');
    const chatObfuscated = JavaScriptObfuscator.obfuscate(chatMerged, obfuscatorOptions).getObfuscatedCode();
    fs.writeFileSync(path.join(distDir, chatFileName), chatObfuscated);
    
    const chatOriginalSize = Buffer.byteLength(chatMerged, 'utf8');
    const chatObfuscatedSize = Buffer.byteLength(chatObfuscated, 'utf8');
    console.log(`✅ ${chatFileName}`);
    console.log(`   合并: ${chatFiles.length} 个文件 → ${(chatOriginalSize / 1024).toFixed(2)} KB`);
    console.log(`   混淆后: ${(chatObfuscatedSize / 1024).toFixed(2)} KB\n`);
    
    // 处理登录页 JS（合并 crypto-utils + login）
    console.log('📦 合并登录页 JS 文件...');
    const loginMerged = mergeFiles(loginFiles);
    const loginHash = generateHash(loginMerged);
    const loginFileName = `auth.${loginHash}.js`;
    
    console.log('🔐 混淆登录页代码...');
    const loginObfuscated = JavaScriptObfuscator.obfuscate(loginMerged, obfuscatorOptions).getObfuscatedCode();
    fs.writeFileSync(path.join(distDir, loginFileName), loginObfuscated);
    
    const loginOriginalSize = Buffer.byteLength(loginMerged, 'utf8');
    const loginObfuscatedSize = Buffer.byteLength(loginObfuscated, 'utf8');
    console.log(`✅ ${loginFileName}`);
    console.log(`   合并: ${loginFiles.length} 个文件 → ${(loginOriginalSize / 1024).toFixed(2)} KB`);
    console.log(`   混淆后: ${(loginObfuscatedSize / 1024).toFixed(2)} KB\n`);
    
    // 生成映射文件（供 HTML 模板使用）
    const mapping = {
        chat: chatFileName,
        login: loginFileName,
        generated: new Date().toISOString()
    };
    fs.writeFileSync(path.join(distDir, 'manifest.json'), JSON.stringify(mapping, null, 2));
    
    // 删除原始的单独 JS 文件（保留 backup）
    console.log('🗑️  清理原始 JS 文件...');
    [...chatFiles, ...loginFiles].forEach(file => {
        if (fs.existsSync(file)) {
            fs.unlinkSync(file);
        }
    });
    
    console.log('\n🎉 混淆完成！');
    console.log(`\n📋 输出文件:`);
    console.log(`   聊天室: /static/js/dist/${chatFileName}`);
    console.log(`   登录页: /static/js/dist/${loginFileName}`);
    console.log(`\n✅ HTML 模板会自动加载混淆后的文件，无需手动修改！`);
}

main();
