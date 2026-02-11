/**
 * GitLab OAuth Dashboard - JavaScript
 * Handles all dashboard interactions and real-time updates
 */

let refreshInterval;
let currentRevokeSessionId = null;
let REFRESH_INTERVAL_MS = 3000; // Default: 3 seconds

/**
 * Load dashboard configuration from backend
 */
async function loadConfig() {
    try {
        const response = await fetch('/api/debug/config');
        const config = await response.json();
        
        // Convert seconds to milliseconds
        REFRESH_INTERVAL_MS = config.refresh_interval * 1000;
        
        console.log(`✅ Dashboard config loaded: Refresh every ${config.refresh_interval}s`);
        
        // Update refresh indicator text
        updateRefreshIndicator(config.refresh_interval);
        
        return config;
    } catch (error) {
        console.error('❌ Error loading config, using default 3s:', error);
        REFRESH_INTERVAL_MS = 3000; // Fallback to 3 seconds
    }
}

/**
 * Update refresh indicator text
 */
function updateRefreshIndicator(seconds) {
    const indicator = document.querySelector('.refresh-indicator');
    if (indicator) {
        indicator.innerHTML = `
            <i class="fas fa-sync-alt"></i>
            Auto-refresh every ${seconds} second${seconds !== 1 ? 's' : ''} • Redis-powered session management
        `;
    }
}

/**
 * Tab switching functionality
 */
function switchTab(tabName) {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
    
    event.target.classList.add('active');
    document.getElementById(`tab-${tabName}`).classList.add('active');
}

/**
 * Show toast notification
 */
function showToast(message, type = 'success') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : 'exclamation-circle'}" style="color: var(--${type});"></i>
        <span>${message}</span>
    `;
    container.appendChild(toast);
    
    setTimeout(() => {
        toast.style.animation = 'toastIn 0.3s ease-out reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

/**
 * Open revoke confirmation modal
 */
function openRevokeModal(sessionId, sessionIp, sessionDevice) {
    currentRevokeSessionId = sessionId;
    document.getElementById('revokeSessionId').textContent = sessionId.substring(0, 25) + '...';
    document.getElementById('revokeSessionIp').textContent = sessionIp;
    document.getElementById('revokeSessionDevice').textContent = sessionDevice;
    document.getElementById('revokeModal').classList.add('show');
}

/**
 * Close revoke modal
 */
function closeRevokeModal() {
    document.getElementById('revokeModal').classList.remove('show');
    currentRevokeSessionId = null;
}

/**
 * Confirm session revocation
 */
async function confirmRevoke() {
    if (!currentRevokeSessionId) return;
    
    try {
        const response = await fetch(`/api/admin/sessions/${currentRevokeSessionId}`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' }
        });
        
        if (response.ok) {
            showToast('Session revoked successfully', 'success');
            closeRevokeModal();
            await refreshSessions();
            await refreshLogs();
        } else {
            const error = await response.json();
            showToast(`Failed to revoke: ${error.detail}`, 'error');
        }
    } catch (error) {
        console.error('Error revoking session:', error);
        showToast('Network error while revoking session', 'error');
    }
}

/**
 * Fetch and update dashboard statistics
 */
async function fetchStats() {
    try {
        const response = await fetch('/api/debug/stats');
        const data = await response.json();
        
        document.getElementById('totalSessions').textContent = data.total_sessions || 0;
        document.getElementById('activeSessions').textContent = data.active_sessions || 0;
        document.getElementById('totalEvents').textContent = data.total_events || 0;
        document.getElementById('uptime').textContent = data.uptime || '0m';
        
        // Update Redis status
        const redisCard = document.getElementById('redisStatus');
        const redisValue = redisCard.querySelector('.stat-value');
        const redisSubtext = redisCard.querySelector('.stat-subtext');
        const statusDot = redisCard.querySelector('.status-dot');
        
        if (data.redis_connected) {
            redisValue.textContent = 'Connected';
            redisSubtext.textContent = 'Sub-millisecond latency';
            statusDot.className = 'status-dot online';
            redisCard.className = 'stat-card danger';
        } else {
            redisValue.textContent = 'Disconnected';
            redisSubtext.textContent = 'Check Redis configuration';
            statusDot.className = 'status-dot danger';
            redisCard.className = 'stat-card danger';
            redisCard.style.opacity = '0.7';
        }
    } catch (error) {
        console.error('Stats error:', error);
    }
}

/**
 * Refresh active sessions list
 */
async function refreshSessions() {
    try {
        const response = await fetch('/api/debug/active-sessions');
        const data = await response.json();
        
        const sessionsList = document.getElementById('sessionsList');
        
        if (!data.sessions || data.sessions.length === 0) {
            sessionsList.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-inbox"></i>
                    <p>No active sessions</p>
                    <span style="font-size: 0.875rem;">Sessions will appear here when users authenticate</span>
                </div>
            `;
            return;
        }

        sessionsList.innerHTML = data.sessions.map(session => {
            const isExpired = session.is_expired;
            const progressClass = session.progress_percentage > 80 ? 'danger' : session.progress_percentage > 50 ? 'warning' : '';
            const timeClass = session.progress_percentage > 80 ? 'danger' : '';
            
            return `
                <div class="session-item ${isExpired ? 'expired' : 'active'}">
                    <div class="session-header">
                        <div>
                            <div class="session-id">
                                <i class="fas fa-fingerprint" style="color: var(--primary-light); margin-right: 6px;"></i>
                                ${session.session_id_short || session.session_id.substring(0, 16)}...
                            </div>
                            <span class="session-status ${isExpired ? 'expired' : 'active'}">
                                ${isExpired ? '⏹ Expired' : '● Active'}
                            </span>
                        </div>
                        ${!isExpired ? `
                            <button class="btn btn-danger btn-sm" onclick="openRevokeModal('${session.session_id}', '${session.ip_address}', '${session.user_agent?.device || 'Unknown'}')">
                                <i class="fas fa-ban"></i>
                            </button>
                        ` : ''}
                    </div>
                    
                    <div class="session-meta">
                        <div class="meta-item">
                            <i class="fas fa-globe"></i>
                            <span>${session.ip_address}</span>
                        </div>
                        <div class="meta-item">
                            <i class="fas fa-desktop"></i>
                            <span>${session.user_agent?.device || 'Unknown'}</span>
                        </div>
                        <div class="meta-item">
                            <i class="fab fa-${getBrowserIcon(session.user_agent?.browser)}"></i>
                            <span>${session.user_agent?.browser || 'Unknown'}</span>
                        </div>
                        <div class="meta-item">
                            <i class="fas fa-${getOSIcon(session.user_agent?.os)}"></i>
                            <span>${session.user_agent?.os || 'Unknown'}</span>
                        </div>
                    </div>
                    
                    <div class="session-progress">
                        <div class="progress-bar">
                            <div class="progress-fill ${progressClass}" style="width: ${session.progress_percentage}%"></div>
                        </div>
                        <div class="session-time">
                            <span>Created: ${session.created_at}</span>
                            <span class="${timeClass}" style="font-weight: 600;">${session.time_remaining}</span>
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    } catch (error) {
        console.error('Sessions error:', error);
        document.getElementById('sessionsList').innerHTML = `
            <div class="empty-state">
                <i class="fas fa-exclamation-circle" style="color: var(--danger);"></i>
                <p>Failed to load sessions</p>
            </div>
        `;
    }
}

/**
 * Get browser icon class
 */
function getBrowserIcon(browser) {
    if (!browser) return 'globe';
    const b = browser.toLowerCase();
    if (b.includes('chrome')) return 'chrome';
    if (b.includes('firefox')) return 'firefox';
    if (b.includes('safari')) return 'safari';
    if (b.includes('edge')) return 'edge';
    return 'globe';
}

/**
 * Get operating system icon class
 */
function getOSIcon(os) {
    if (!os) return 'laptop';
    const o = os.toLowerCase();
    if (o.includes('windows')) return 'windows';
    if (o.includes('mac') || o.includes('darwin')) return 'apple';
    if (o.includes('linux')) return 'linux';
    if (o.includes('android')) return 'android';
    if (o.includes('ios')) return 'apple';
    return 'laptop';
}

/**
 * Refresh authentication logs
 */
async function refreshLogs() {
    try {
        const response = await fetch('/api/debug/auth-logs?limit=20');
        const data = await response.json();
        
        const eventsList = document.getElementById('eventsList');
        
        if (!data.events || data.events.length === 0) {
            eventsList.innerHTML = `
                <div class="empty-state" style="padding: 24px;">
                    <i class="fas fa-file-alt"></i>
                    <p>No events recorded</p>
                </div>
            `;
            return;
        }

        eventsList.innerHTML = data.events.map(event => {
            const iconClass = getEventIcon(event.event);
            return `
                <div class="log-item">
                    <div class="log-icon ${iconClass.type}">
                        <i class="fas ${iconClass.icon}"></i>
                    </div>
                    <div class="log-content">
                        <div class="log-time">${event.timestamp}</div>
                        <div class="log-event">${event.event}</div>
                        <div class="log-details">${event.details}</div>
                    </div>
                </div>
            `;
        }).join('');
    } catch (error) {
        console.error('Logs error:', error);
    }
}

/**
 * Get event icon and type based on event name
 */
function getEventIcon(event) {
    const e = event.toLowerCase();
    if (e.includes('login') || e.includes('success')) return { icon: 'fa-check', type: 'success' };
    if (e.includes('error') || e.includes('fail') || e.includes('revoke')) return { icon: 'fa-times', type: 'error' };
    if (e.includes('start') || e.includes('init')) return { icon: 'fa-rocket', type: 'info' };
    if (e.includes('warn')) return { icon: 'fa-exclamation', type: 'warning' };
    return { icon: 'fa-info', type: 'info' };
}

/**
 * Clear all authentication logs
 */
async function clearLogs() {
    if (!confirm('Permanently delete all authentication logs? This action cannot be undone.')) return;
    
    try {
        await fetch('/api/debug/clear-logs', { method: 'DELETE' });
        showToast('All logs cleared successfully', 'success');
        await refreshLogs();
    } catch (error) {
        showToast('Failed to clear logs', 'error');
    }
}

/**
 * Refresh all dashboard data
 */
async function refreshAll() {
    await Promise.all([
        fetchStats(),
        refreshSessions(),
        refreshLogs()
    ]);
}

/**
 * Start auto-refresh with configured interval
 */
function startAutoRefresh() {
    // Clear existing interval if any
    if (refreshInterval) {
        clearInterval(refreshInterval);
    }
    
    // Start new interval with configured value
    refreshInterval = setInterval(refreshAll, REFRESH_INTERVAL_MS);
    console.log(`🔄 Auto-refresh started: Every ${REFRESH_INTERVAL_MS / 1000}s`);
}

// ==================== Event Listeners ====================

/**
 * Close modal on escape key
 */
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeRevokeModal();
    }
});

/**
 * Initialize dashboard on DOM ready
 */
document.addEventListener('DOMContentLoaded', async () => {
    // Setup modal click-outside-to-close
    const modal = document.getElementById('revokeModal');
    if (modal) {
        modal.addEventListener('click', (e) => {
            if (e.target.id === 'revokeModal') {
                closeRevokeModal();
            }
        });
    }
    
    // Load configuration first
    await loadConfig();
    
    // Initial data load
    await refreshAll();
    
    // Start auto-refresh with configured interval
    startAutoRefresh();
});

/**
 * Cleanup on page unload
 */
window.addEventListener('beforeunload', () => {
    if (refreshInterval) {
        clearInterval(refreshInterval);
        console.log('🛑 Auto-refresh stopped');
    }
});

let currentZoom = 1;
let diagramContent = '';

/**
 * Open fullscreen diagram view
 */
function openFullscreenDiagram() {
    const modal = document.getElementById('diagramModal');
    const fullscreenContainer = document.getElementById('mermaidFullscreen');
    const originalDiagram = document.querySelector('.diagram-container .mermaid');
    
    // Store diagram content
    if (originalDiagram) {
        diagramContent = originalDiagram.innerHTML;
        fullscreenContainer.innerHTML = diagramContent;
        fullscreenContainer.classList.add('mermaid');
        
        // Re-render mermaid in fullscreen
        if (typeof mermaid !== 'undefined') {
            mermaid.init(undefined, fullscreenContainer);
        }
    }
    
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
    currentZoom = 1;
    updateZoomDisplay();
}

/**
 * Close fullscreen diagram
 */
function closeFullscreenDiagram() {
    const modal = document.getElementById('diagramModal');
    modal.classList.remove('active');
    document.body.style.overflow = '';
    currentZoom = 1;
}

/**
 * Zoom diagram in/out
 */
function zoomDiagram(delta) {
    currentZoom += delta;
    currentZoom = Math.max(0.5, Math.min(currentZoom, 3)); // Limit between 50% and 300%
    
    const diagram = document.getElementById('mermaidFullscreen');
    diagram.style.transform = `scale(${currentZoom})`;
    
    updateZoomDisplay();
}

/**
 * Reset zoom to 100%
 */
function resetZoom() {
    currentZoom = 1;
    const diagram = document.getElementById('mermaidFullscreen');
    diagram.style.transform = `scale(1)`;
    updateZoomDisplay();
}

/**
 * Update zoom level display
 */
function updateZoomDisplay() {
    const zoomDisplay = document.getElementById('zoomLevel');
    if (zoomDisplay) {
        zoomDisplay.textContent = `${Math.round(currentZoom * 100)}%`;
    }
}

// Update ESC key handler
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        closeFullscreenDiagram();
        closeRevokeModal();
    }
});