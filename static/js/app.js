class MultiAgentDiscussionApp {
    constructor() {
        this.socket = null;
        this.isConnected = false;
        this.isDiscussionRunning = false;
        this.currentSession = null;
        this.currentRound = 0;
        this.maxRounds = 5;
        this.historySessions = [];
        this.selectedHistoryFile = null;
        this.logs = [];
        
        this.init();
    }
    
    init() {
        this.bindEvents();
        this.connectSocket();
        this.checkEnvironment();
        this.loadHistory();
    }
    
    bindEvents() {
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', () => this.switchTab(btn.dataset.tab));
        });
        
        document.getElementById('start-btn').addEventListener('click', () => this.startDiscussion());
        document.getElementById('stop-btn').addEventListener('click', () => this.stopDiscussion());
        document.getElementById('clear-btn').addEventListener('click', () => this.clearResults());
        
        document.getElementById('clear-logs-btn').addEventListener('click', () => this.clearLogs());
        document.getElementById('export-logs-btn').addEventListener('click', () => this.exportLogs());
        
        document.getElementById('compare-round-select').addEventListener('change', (e) => this.onCompareRoundChange(e));
        
        document.getElementById('export-result-btn').addEventListener('click', () => this.exportResult());
        document.getElementById('download-json-btn').addEventListener('click', () => this.downloadJson());
    }
    
    connectSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const host = window.location.host;
        const socketUrl = `${protocol}//${host}`;
        
        this.addLog('info', `正在连接到服务器: ${socketUrl}`);
        
        this.socket = io(socketUrl, {
            transports: ['websocket', 'polling'],
            reconnection: true,
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000
        });
        
        this.socket.on('connect', () => {
            this.isConnected = true;
            this.updateConnectionStatus(true);
            this.addLog('success', '已连接到服务器');
        });
        
        this.socket.on('disconnect', () => {
            this.isConnected = false;
            this.updateConnectionStatus(false);
            this.addLog('warning', '与服务器断开连接');
        });
        
        this.socket.on('connected', (data) => {
            this.addLog('info', `会话ID: ${data.sid}`);
        });
        
        this.socket.on('pong', (data) => {
            console.log('Pong received:', data);
        });
        
        this.socket.on('discussion_update', (data) => {
            this.handleDiscussionUpdate(data);
        });
        
        this.socket.on('discussion_error', (data) => {
            this.addLog('error', `讨论错误: ${data.message}`);
            this.showToast('error', `讨论出错: ${data.message}`);
        });
    }
    
    updateConnectionStatus(connected) {
        const statusEl = document.getElementById('connection-status');
        const dotEl = statusEl.querySelector('.status-dot');
        const textEl = statusEl.querySelector('.status-text');
        
        if (connected) {
            dotEl.className = 'status-dot connected';
            textEl.textContent = '已连接';
            textEl.style.color = 'inherit';
        } else {
            dotEl.className = 'status-dot disconnected';
            textEl.textContent = '未连接';
            textEl.style.color = 'var(--danger-color)';
        }
    }
    
    async checkEnvironment() {
        try {
            const response = await fetch('/api/environment');
            const data = await response.json();
            
            const envEl = document.getElementById('env-status');
            const envText = envEl.querySelector('.env-text');
            
            if (data.status === 'ready') {
                envText.textContent = '✓ 环境就绪';
                envText.style.color = 'var(--success-color)';
            } else {
                envText.textContent = '⚠ 配置错误';
                envText.style.color = 'var(--danger-color)';
                
                if (data.errors && data.errors.length > 0) {
                    data.errors.forEach(err => {
                        this.addLog('error', err);
                    });
                }
            }
            
            this.updateAgentStatus(data.config?.agents_available);
            
        } catch (error) {
            this.addLog('error', `环境检查失败: ${error.message}`);
        }
    }
    
    updateAgentStatus(agents) {
        if (!agents) return;
        
        const updateStatus = (id, available, modelName) => {
            const el = document.getElementById(id);
            const card = el.closest('.status-card');
            
            if (available) {
                el.textContent = '可用';
                el.className = 'card-value available';
                card.classList.add('available');
                card.classList.remove('unavailable');
            } else {
                el.textContent = '未配置';
                el.className = 'card-value unavailable';
                card.classList.add('unavailable');
                card.classList.remove('available');
            }
        };
        
        updateStatus('agent-a-status', agents.A, 'qwen-max');
        updateStatus('agent-b-status', agents.B, 'deepseek-chat');
        updateStatus('agent-c-status', agents.C, 'qwen-turbo');
    }
    
    async loadHistory() {
        try {
            const response = await fetch('/api/history?limit=20');
            const data = await response.json();
            
            this.historySessions = data.sessions || [];
            this.renderHistoryList();
            
        } catch (error) {
            this.addLog('error', `加载历史记录失败: ${error.message}`);
            document.getElementById('history-list').innerHTML = 
                '<div class="loading-text">加载失败</div>';
        }
    }
    
    renderHistoryList() {
        const container = document.getElementById('history-list');
        
        if (this.historySessions.length === 0) {
            container.innerHTML = '<div class="loading-text">暂无历史记录</div>';
            return;
        }
        
        container.innerHTML = this.historySessions.map((session, index) => `
            <div class="history-item ${this.selectedHistoryFile === session.filename ? 'selected' : ''}" 
                 data-filename="${session.filename}"
                 data-index="${index}">
                <div class="history-problem" title="${this.escapeHtml(session.problem)}">
                    ${this.escapeHtml(session.problem.substring(0, 50))}${session.problem.length > 50 ? '...' : ''}
                </div>
                <div class="history-meta">
                    <span>${session.total_rounds}轮</span>
                    <span class="history-score">${session.best_score !== null ? session.best_score + '/10' : '-'}</span>
                </div>
            </div>
        `).join('');
        
        container.querySelectorAll('.history-item').forEach(item => {
            item.addEventListener('click', () => {
                this.loadHistorySession(item.dataset.filename);
            });
        });
    }
    
    async loadHistorySession(filename) {
        try {
            const response = await fetch(`/api/history/${encodeURIComponent(filename)}`);
            const session = await response.json();
            
            if (!session) {
                this.showToast('error', '无法加载会话');
                return;
            }
            
            this.selectedHistoryFile = filename;
            this.currentSession = session;
            
            this.renderHistoryList();
            
            this.fillSessionToUI(session);
            
            this.showToast('info', '已加载历史会话');
            this.addLog('info', `已加载历史会话: ${session.problem.substring(0, 30)}...`);
            
        } catch (error) {
            this.addLog('error', `加载会话失败: ${error.message}`);
            this.showToast('error', '加载会话失败');
        }
    }
    
    fillSessionToUI(session) {
        document.getElementById('problem-input').value = session.problem || '';
        
        if (session.rounds && session.rounds.length > 0) {
            this.currentRound = session.rounds.length;
            this.maxRounds = session.max_rounds || 5;
            
            this.updateProgress(this.currentRound, this.maxRounds);
            
            this.updateCompareSelector(session.rounds);
            
            const latestRound = session.rounds[session.rounds.length - 1];
            this.displayAgentContent('A', latestRound.agents_proposals?.A || '');
            this.displayAgentContent('B', latestRound.agents_proposals?.B || '');
            
            if (latestRound.judge_evaluation) {
                this.displayJudgeContent(latestRound.judge_evaluation);
            }
            
            if (session.best_solution) {
                this.displayResult(session);
            }
        }
    }
    
    async startDiscussion() {
        const problem = document.getElementById('problem-input').value.trim();
        const maxRounds = parseInt(document.getElementById('max-rounds').value);
        
        if (!problem) {
            this.showToast('warning', '请输入讨论问题');
            return;
        }
        
        this.isDiscussionRunning = true;
        this.currentRound = 0;
        this.maxRounds = maxRounds;
        this.currentSession = null;
        this.selectedHistoryFile = null;
        
        this.updateUILocked(true);
        
        this.clearAgentContents();
        this.clearLogs();
        
        this.addLog('info', `开始讨论: ${problem}`);
        this.addLog('info', `最大轮数: ${maxRounds}`);
        
        try {
            const response = await fetch('/api/discussion/start', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    problem: problem,
                    max_rounds: maxRounds
                })
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.addLog('success', '讨论已启动');
                this.showToast('success', '讨论已开始');
            } else {
                throw new Error(data.error || '启动讨论失败');
            }
            
        } catch (error) {
            this.addLog('error', `启动讨论失败: ${error.message}`);
            this.showToast('error', `启动失败: ${error.message}`);
            this.updateUILocked(false);
            this.isDiscussionRunning = false;
        }
    }
    
    async stopDiscussion() {
        if (!this.isDiscussionRunning) {
            return;
        }
        
        try {
            const response = await fetch('/api/discussion/stop', {
                method: 'POST'
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.addLog('warning', '讨论已停止');
                this.showToast('warning', '讨论已停止');
            }
            
        } catch (error) {
            this.addLog('error', `停止讨论失败: ${error.message}`);
        }
        
        this.updateUILocked(false);
        this.isDiscussionRunning = false;
    }
    
    clearResults() {
        this.clearAgentContents();
        this.clearLogs();
        this.clearResult();
        this.currentSession = null;
        this.selectedHistoryFile = null;
        this.currentRound = 0;
        
        document.getElementById('progress-text').textContent = '等待开始讨论...';
        document.getElementById('round-indicator').textContent = '轮次: 0/0';
        document.getElementById('progress-fill').style.width = '0%';
        
        document.getElementById('compare-round-select').innerHTML = '<option value="">暂无数据</option>';
        
        this.renderHistoryList();
        
        this.showToast('info', '结果已清空');
    }
    
    handleDiscussionUpdate(event) {
        const { type, timestamp, data } = event;
        
        switch (type) {
            case 'session_start':
                this.addLog('info', `讨论会话开始: ${data.problem}`);
                this.maxRounds = data.max_rounds;
                this.updateProgress(0, this.maxRounds);
                break;
                
            case 'round_start':
                this.currentRound = data.round_num;
                this.addLog('info', `第${data.round_num}轮讨论开始: ${data.message}`);
                this.updateProgress(this.currentRound - 1, this.maxRounds);
                document.getElementById('progress-text').textContent = data.message;
                break;
                
            case 'agent_thinking':
                this.addLog(data.agent === 'A' ? 'agent-a' : data.agent === 'B' ? 'agent-b' : 'judge', 
                    `${data.agent === 'A' ? '智能体A' : data.agent === 'B' ? '智能体B' : '裁判'}: ${data.message}`);
                this.showAgentThinking(data.agent);
                break;
                
            case 'agent_response':
                this.addLog('success', `${data.agent === 'A' ? '智能体A' : '智能体B'}: ${data.message}`);
                break;
                
            case 'judge_start':
                this.addLog('judge', `裁判开始评估第${data.round_num}轮方案`);
                document.getElementById('progress-text').textContent = data.message;
                break;
                
            case 'judge_complete':
                this.addLog('judge', `第${data.round_num}轮评估完成 - A: ${data.a_score}/10, B: ${data.b_score}/10`);
                this.displayJudgeScore(data.a_score, data.b_score);
                break;
                
            case 'round_complete':
                this.addLog('success', `第${data.round_num}轮讨论完成`);
                if (data.proposals) {
                    if (data.proposals.A) this.displayAgentContent('A', data.proposals.A);
                    if (data.proposals.B) this.displayAgentContent('B', data.proposals.B);
                }
                this.updateProgress(this.currentRound, this.maxRounds);
                this.updateRoundInSelector(data.round_num);
                break;
                
            case 'perfect_solution':
                this.addLog('success', `找到完美解决方案! 轮次: ${data.round_num}, 评分: ${data.score}/10`);
                this.showToast('success', '找到完美解决方案!');
                break;
                
            case 'selecting_best':
                this.addLog('info', data.message);
                break;
                
            case 'discussion_complete':
                this.addLog('success', '讨论已完成!');
                this.isDiscussionRunning = false;
                this.updateUILocked(false);
                this.updateProgress(this.currentRound, this.maxRounds);
                document.getElementById('progress-text').textContent = '讨论完成';
                
                if (data.best_solution) {
                    this.displayResult(data);
                }
                
                this.loadHistory();
                this.showToast('success', '讨论完成!');
                break;
                
            case 'discussion_stopped':
            case 'stopped':
                this.addLog('warning', data.message);
                this.isDiscussionRunning = false;
                this.updateUILocked(false);
                break;
                
            case 'error':
                this.addLog('error', `错误: ${data.message}`);
                this.showToast('error', data.message);
                break;
        }
    }
    
    showAgentThinking(agent) {
        const agentId = agent === 'A' ? 'agent-a' : agent === 'B' ? 'agent-b' : 'judge';
        const contentEl = document.getElementById(`${agentId}-content`);
        
        if (agent !== 'judge') {
            contentEl.innerHTML = `
                <div class="waiting-indicator">
                    <div class="loading-spinner"></div>
                    <p>智能体${agent}正在思考中...</p>
                </div>
            `;
        } else {
            contentEl.innerHTML = `
                <div class="waiting-indicator">
                    <div class="loading-spinner"></div>
                    <p>裁判正在评估方案...</p>
                </div>
            `;
        }
    }
    
    displayAgentContent(agent, content) {
        const agentId = agent === 'A' ? 'agent-a' : 'agent-b';
        const contentEl = document.getElementById(`${agentId}-content`);
        
        contentEl.innerHTML = `<div class="proposal-content">${this.formatMarkdown(content)}</div>`;
        contentEl.scrollTop = contentEl.scrollHeight;
    }
    
    displayJudgeContent(content) {
        const contentEl = document.getElementById('judge-content');
        contentEl.innerHTML = `<div class="proposal-content">${this.formatMarkdown(content)}</div>`;
        contentEl.scrollTop = contentEl.scrollHeight;
    }
    
    displayJudgeScore(aScore, bScore) {
        this.addLog('judge', `A方案评分: ${aScore}/10, B方案评分: ${bScore}/10`);
    }
    
    displayResult(data) {
        const placeholder = document.getElementById('result-placeholder');
        const content = document.getElementById('result-content');
        
        placeholder.style.display = 'none';
        content.style.display = 'flex';
        
        document.getElementById('result-round').textContent = `轮次: ${data.total_rounds || this.currentRound}`;
        document.getElementById('result-score').textContent = `评分: ${data.best_score}/10`;
        document.getElementById('result-agent').textContent = `智能体: ${data.best_agent || '-'}`;
        
        const scoreEl = document.getElementById('result-score');
        if (data.best_score >= 8) {
            scoreEl.className = 'meta-item score-high';
        } else {
            scoreEl.className = 'meta-item';
        }
        
        document.getElementById('result-solution').innerHTML = this.formatMarkdown(data.best_solution);
        
        this.switchTab('result');
    }
    
    formatMarkdown(text) {
        if (!text) return '';
        
        let html = this.escapeHtml(text);
        
        html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>');
        html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
        html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');
        
        html = html.replace(/^\d+\. (.+)$/gm, '<li>$1</li>');
        html = html.replace(/^- (.+)$/gm, '<li>$1</li>');
        
        html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
        html = html.replace(/\*(.+?)\*/g, '<em>$1</em>');
        
        html = html.replace(/\n/g, '<br>');
        
        return html;
    }
    
    updateUILocked(locked) {
        document.getElementById('start-btn').disabled = locked;
        document.getElementById('stop-btn').disabled = !locked;
        document.getElementById('problem-input').disabled = locked;
        document.getElementById('max-rounds').disabled = locked;
    }
    
    updateProgress(current, max) {
        const percentage = max > 0 ? (current / max) * 100 : 0;
        document.getElementById('progress-fill').style.width = `${percentage}%`;
        document.getElementById('round-indicator').textContent = `轮次: ${current}/${max}`;
    }
    
    clearAgentContents() {
        ['agent-a', 'agent-b', 'judge'].forEach(id => {
            const contentEl = document.getElementById(`${id}-content`);
            contentEl.innerHTML = `
                <div class="waiting-indicator">
                    <div class="loading-spinner"></div>
                    <p>等待开始讨论...</p>
                </div>
            `;
        });
    }
    
    clearLogs() {
        this.logs = [];
        document.getElementById('logs-container').innerHTML = `
            <div class="log-entry log-info">
                <span class="log-time">[系统]</span>
                <span class="log-message">日志已清空</span>
            </div>
        `;
    }
    
    clearResult() {
        const placeholder = document.getElementById('result-placeholder');
        const content = document.getElementById('result-content');
        placeholder.style.display = 'flex';
        content.style.display = 'none';
    }
    
    addLog(type, message) {
        const timestamp = new Date().toLocaleTimeString('zh-CN', { hour12: false });
        const logEntry = {
            type: type,
            timestamp: timestamp,
            message: message
        };
        
        this.logs.push(logEntry);
        
        const container = document.getElementById('logs-container');
        const logEl = document.createElement('div');
        logEl.className = `log-entry log-${type}`;
        logEl.innerHTML = `
            <span class="log-time">[${timestamp}]</span>
            <span class="log-message">${this.escapeHtml(message)}</span>
        `;
        container.appendChild(logEl);
        container.scrollTop = container.scrollHeight;
    }
    
    exportLogs() {
        if (this.logs.length === 0) {
            this.showToast('warning', '没有可导出的日志');
            return;
        }
        
        const content = this.logs.map(log => 
            `[${log.timestamp}] [${log.type.toUpperCase()}] ${log.message}`
        ).join('\n');
        
        const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `discussion_logs_${this.getTimestamp()}.txt`;
        a.click();
        URL.revokeObjectURL(url);
        
        this.showToast('success', '日志已导出');
    }
    
    updateCompareSelector(rounds) {
        const select = document.getElementById('compare-round-select');
        
        if (!rounds || rounds.length === 0) {
            select.innerHTML = '<option value="">暂无数据</option>';
            return;
        }
        
        select.innerHTML = rounds.map((round, index) => {
            const hasJudge = round.judge_evaluation !== null && round.judge_evaluation !== undefined;
            return `<option value="${index}">第 ${round.round_num} 轮 ${hasJudge ? '(已评判)' : '(初始方案)'}</option>`;
        }).join('');
        
        select.value = rounds.length - 1;
        this.onCompareRoundChange({ target: { value: rounds.length - 1 } });
    }
    
    updateRoundInSelector(roundNum) {
        if (!this.currentSession || !this.currentSession.rounds) return;
        
        const rounds = this.currentSession.rounds;
        if (rounds.length >= roundNum) {
            this.updateCompareSelector(rounds);
        }
    }
    
    onCompareRoundChange(e) {
        const index = parseInt(e.target.value);
        
        if (isNaN(index) || !this.currentSession || !this.currentSession.rounds) {
            return;
        }
        
        const round = this.currentSession.rounds[index];
        if (!round) return;
        
        const aContent = document.getElementById('compare-a-content');
        const bContent = document.getElementById('compare-b-content');
        const aScore = document.getElementById('compare-a-score');
        const bScore = document.getElementById('compare-b-score');
        
        const aProposal = round.agents_proposals?.A || '';
        const bProposal = round.agents_proposals?.B || '';
        
        aContent.innerHTML = this.formatMarkdown(aProposal) || '<p class="empty-text">暂无方案</p>';
        bContent.innerHTML = this.formatMarkdown(bProposal) || '<p class="empty-text">暂无方案</p>';
        
        if (round.a_score !== null && round.a_score !== undefined) {
            aScore.textContent = `${round.a_score}/10`;
            aScore.className = `score-badge ${round.a_score >= 8 ? 'high' : ''}`;
        } else {
            aScore.textContent = '-';
            aScore.className = 'score-badge';
        }
        
        if (round.b_score !== null && round.b_score !== undefined) {
            bScore.textContent = `${round.b_score}/10`;
            bScore.className = `score-badge ${round.b_score >= 8 ? 'high' : ''}`;
        } else {
            bScore.textContent = '-';
            bScore.className = 'score-badge';
        }
    }
    
    switchTab(tabName) {
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.tab === tabName);
        });
        
        document.querySelectorAll('.tab-panel').forEach(panel => {
            panel.classList.toggle('active', panel.id === `tab-${tabName}`);
        });
    }
    
    async exportResult() {
        if (!this.selectedHistoryFile && !this.currentSession) {
            this.showToast('warning', '没有可导出的结果');
            return;
        }
        
        const filename = this.selectedHistoryFile;
        if (!filename) {
            this.showToast('warning', '请先保存讨论或加载历史记录');
            return;
        }
        
        try {
            window.open(`/api/history/${encodeURIComponent(filename)}/export`, '_blank');
            this.showToast('success', '正在导出报告...');
        } catch (error) {
            this.addLog('error', `导出失败: ${error.message}`);
            this.showToast('error', '导出失败');
        }
    }
    
    async downloadJson() {
        if (!this.selectedHistoryFile && !this.currentSession) {
            this.showToast('warning', '没有可下载的结果');
            return;
        }
        
        const filename = this.selectedHistoryFile;
        if (!filename) {
            this.showToast('warning', '请先保存讨论或加载历史记录');
            return;
        }
        
        try {
            window.open(`/api/history/${encodeURIComponent(filename)}/download`, '_blank');
            this.showToast('success', '正在下载JSON...');
        } catch (error) {
            this.addLog('error', `下载失败: ${error.message}`);
            this.showToast('error', '下载失败');
        }
    }
    
    showToast(type, message) {
        const container = document.getElementById('toast-container');
        
        const icons = {
            success: '✓',
            error: '✗',
            warning: '⚠',
            info: 'ℹ'
        };
        
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <span class="toast-icon">${icons[type] || 'ℹ'}</span>
            <span class="toast-message">${this.escapeHtml(message)}</span>
        `;
        
        container.appendChild(toast);
        
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateX(100%)';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }
    
    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    getTimestamp() {
        return new Date().toISOString().replace(/[:.]/g, '-').slice(0, -5);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.app = new MultiAgentDiscussionApp();
});
