// API 基础配置
const API_BASE = '/api';

// 数据模式状态管理
let dataMode = 'live'; // 'live' 或 'mock'

// 时间格式化工具
function formatDateTime(isoString) {
    if (!isoString) return '-';
    const date = new Date(isoString);
    return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function formatDateShort(isoString) {
    if (!isoString) return '-';
    const date = new Date(isoString);
    return date.toLocaleDateString('zh-CN', {
        month: '2-digit',
        day: '2-digit'
    });
}

function timeAgo(isoString) {
    if (!isoString) return '-';
    const date = new Date(isoString);
    const now = new Date();
    const diff = now - date;
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(minutes / 60);
    const days = Math.floor(hours / 24);

    if (days > 0) return `${days}天前`;
    if (hours > 0) return `${hours}小时前`;
    if (minutes > 0) return `${minutes}分钟前`;
    return '刚刚';
}

// DOM 加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('product-table')) {
        initIndexPage();
    } else if (document.getElementById('product-title')) {
        initProductPage();
    }
});

// 首页逻辑
function initIndexPage() {
    loadProducts();
    initDataModeToggle();

    document.getElementById('add-product-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        const asin = document.getElementById('asin-input').value.trim();

        try {
            const response = await fetch(`${API_BASE}/products`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ asin })
            });

            if (!response.ok) {
                const error = await response.json();
                alert(error.error || 'Failed to add product');
                return;
            }

            loadProducts();
            document.getElementById('asin-input').value = '';
        } catch (err) {
            console.error('Add product failed:', err);
            alert('Network error');
        }
    });
}

// 产品页逻辑
function initProductPage() {
    const productId = window.location.pathname.split('/').pop();
    loadProductData(productId);
}

// 加载产品列表
async function loadProducts() {
    try {
        const response = await fetch(`${API_BASE}/products`);
        const payload = await response.json();
        if (!payload.ok) throw new Error(payload.error || 'API error');

        const grouped = payload.data || {};
        const tableBody = document.getElementById('product-table');
        const rows = [];
        let firstAsin = null;
        for (const asin of Object.keys(grouped)) {
            const item = grouped[asin];
            const latest = item.latest || {};
            if (!firstAsin) firstAsin = asin;
            const titleShort = (item.title || latest.title || 'N/A').length > 40
                ? (item.title || latest.title).substring(0, 40) + '...'
                : (item.title || latest.title || 'N/A');

            rows.push(`
                <tr onclick="selectAsin('${asin}')" style="cursor:pointer;" class="align-middle">
                    <td><code class="text-primary">${asin}</code></td>
                    <td title="${item.title || latest.title || ''}">${titleShort}</td>
                    <td>${latest.price != null ? '<span class="text-success fw-bold">$' + latest.price.toFixed(2) + '</span>' : '<span class="text-muted">N/A</span>'}</td>
                    <td>${latest.reviews != null ? '<span class="text-info">' + latest.reviews.toLocaleString() + '</span>' : '<span class="text-muted">N/A</span>'}</td>
                    <td>${latest.bsr != null ? '<span class="text-warning">#' + latest.bsr.toLocaleString() + '</span>' : '<span class="text-muted">N/A</span>'}</td>
                    <td>${latest.est_daily_sales != null ? '<span class="fw-bold">' + latest.est_daily_sales.toFixed(1) + '</span>/天' : '<span class="text-muted">N/A</span>'}</td>
                    <td><span id="score-${item.id}" class="badge bg-secondary">计算中...</span></td>
                    <td style="white-space: nowrap;">
                        <a href="/product/${item.id}" class="btn btn-sm btn-outline-primary me-1" title="查看详情">
                            <i class="bi bi-eye me-1"></i>View
                        </a>
                        ${dataMode === 'live' ? `
                        <button class="btn btn-sm btn-outline-success me-1" onclick="event.stopPropagation(); fetchNow(${item.id}, '${asin}')" title="立即抓取">
                            <i class="bi bi-arrow-clockwise me-1"></i>Fetch
                        </button>` : ''}
                        <button class="btn btn-sm btn-outline-danger" onclick="event.stopPropagation(); deleteProduct(${item.id})" title="删除">
                            <i class="bi bi-trash me-1"></i>Delete
                        </button>
                    </td>
                </tr>`);
        }
        tableBody.innerHTML = rows.join('') || '<tr><td colspan="8" class="text-center text-muted p-4"><i class="bi bi-inbox"></i> 暂无产品数据</td></tr>';

        // 计算每个产品的机会评分
        for (const asin of Object.keys(grouped)) {
            const item = grouped[asin];
            calculateOpportunityScore(item.id);
        }

        if (firstAsin) {
            selectAsin(firstAsin, grouped[firstAsin]);
        } else {
            renderOverviewChart(null);
        }
    } catch (err) {
        console.error('Load products failed:', err);
    }
}

// 加载单个产品数据
async function loadProductData(productId) {
    try {
        const [chartRes, listRes] = await Promise.all([
            fetch(`${API_BASE}/products/${productId}/chart-data`),
            fetch(`${API_BASE}/products`)
        ]);

        const chartJson = await chartRes.json();
        const listJson = await listRes.json();

        const chartData = chartJson && chartJson.ok ? chartJson.data : chartJson;
        const grouped = listJson && listJson.ok ? listJson.data : {};

        // Find product by id in grouped map
        let product = null;
        let asin = null;
        for (const k of Object.keys(grouped || {})) {
            if ((grouped[k]?.id || '').toString() === String(productId)) {
                product = grouped[k];
                asin = k;
                break;
            }
        }

        const title = (chartData?.meta?.title) || (product?.title) || asin || `Product ${productId}`;
        const latest = (chartData?.meta?.latest) || (product?.latest) || {};
        document.getElementById('product-title').textContent = title;

        // Render meta panel with enhanced styling
        const metaEl = document.getElementById('product-meta');
        if (product) {
            metaEl.innerHTML = `
                <div class="row mb-2">
                    <div class="col-4 text-muted">ASIN:</div>
                    <div class="col-8"><code class="text-primary">${asin}</code></div>
                </div>
                <div class="row mb-2">
                    <div class="col-4 text-muted">价格:</div>
                    <div class="col-8">${latest.price != null ? '<span class="text-success fw-bold fs-5">$' + latest.price.toFixed(2) + '</span>' : '<span class="text-muted">N/A</span>'}</div>
                </div>
                <div class="row mb-2">
                    <div class="col-4 text-muted">评论:</div>
                    <div class="col-8">${latest.reviews != null ? '<span class="text-info fw-bold">' + latest.reviews.toLocaleString() + '</span>' : '<span class="text-muted">N/A</span>'}</div>
                </div>
                <div class="row mb-2">
                    <div class="col-4 text-muted">BSR:</div>
                    <div class="col-8">${latest.bsr != null ? '<span class="text-warning fw-bold">#' + latest.bsr.toLocaleString() + '</span>' : '<span class="text-muted">N/A</span>'}</div>
                </div>
                <div class="row mb-2">
                    <div class="col-4 text-muted">日销量:</div>
                    <div class="col-8">${latest.est_daily_sales != null ? '<span class="fw-bold text-dark">' + latest.est_daily_sales.toFixed(1) + '</span> 件/天' : '<span class="text-muted">N/A</span>'}</div>
                </div>
                <div class="row mb-2">
                    <div class="col-4 text-muted">月销量:</div>
                    <div class="col-8">${latest.est_monthly_sales != null ? '<span class="fw-bold text-dark">' + latest.est_monthly_sales.toFixed(0) + '</span> 件/月' : '<span class="text-muted">N/A</span>'}</div>
                </div>
                <hr>
                <div class="row">
                    <div class="col-4 text-muted small">更新:</div>
                    <div class="col-8 small text-muted">${timeAgo(latest.ts)}</div>
                </div>
            `;
        } else {
            metaEl.innerHTML = '<div class="text-center text-muted p-4">暂无数据</div>';
        }

        initProductCharts(chartData || {});
    } catch (err) {
        console.error('Load product data failed:', err);
    }
}

// 初始化概览图表
let overviewChartInstance = null;
function renderOverviewChart(series) {
    const chartEl = document.getElementById('overview-chart');
    const emptyEl = document.getElementById('overview-empty');
    const ctx = chartEl.getContext('2d');

    if (!series || !series.length) {
        chartEl.style.display = 'none';
        if (emptyEl) emptyEl.style.display = 'block';
        if (overviewChartInstance) {
            overviewChartInstance.destroy();
            overviewChartInstance = null;
        }
        return;
    }

    chartEl.style.display = 'block';
    if (emptyEl) emptyEl.style.display = 'none';

    const labels = series.map(p => p.ts);
    const data = series.map(p => p.est_daily_sales || 0);

    if (overviewChartInstance) overviewChartInstance.destroy();
    overviewChartInstance = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'Est. Daily Sales',
                data,
                borderColor: 'rgb(75, 192, 192)',
                tension: 0.1
            }]
        },
        options: {
            responsive: true,
            scales: {
                y: { beginAtZero: true }
            }
        }
    });
}

async function selectAsin(asin, itemCache) {
    try {
        document.getElementById('selected-asin').textContent = asin;
        let item = itemCache;

        if (!item) {
            const res = await fetch(`${API_BASE}/products`);
            const payload = await res.json();
            item = (payload.data || {})[asin];
        }

        if (!item) {
            renderOverviewChart(null);
            return;
        }

        renderOverviewChart(item.timeseries_7d || []);
    } catch (e) {
        console.error('selectAsin failed', e);
        renderOverviewChart(null);
    }
}

// 立即抓取按钮
async function fetchNow(productId, asin) {
    const btn = document.querySelector(`button[onclick*="fetchNow(${productId}"]`);
    if (!btn) return;

    try {
        // 显示加载状态
        const originalHTML = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<i class="spinner-border spinner-border-sm" role="status"></i>';
        btn.classList.add('loading');

        // 执行抓取
        const response = await fetch(`${API_BASE}/fetch-now/${productId}`, { method: 'POST' });
        const result = await response.json();

        if (result.ok) {
            // 成功提示
            btn.innerHTML = '<i class="bi bi-check-circle text-success me-1"></i>Success';
            setTimeout(() => {
                btn.innerHTML = '<i class="bi bi-arrow-clockwise me-1"></i>Fetch';
                btn.disabled = false;
                btn.classList.remove('loading');
            }, 1500);

            // 刷新数据
            await loadProducts();
            if (asin) await selectAsin(asin);
        } else {
            throw new Error(result.error || 'Fetch failed');
        }
    } catch (e) {
        console.error('fetchNow failed', e);
        // 错误状态
        btn.innerHTML = '<i class="bi bi-exclamation-circle text-danger me-1"></i>Failed';
        setTimeout(() => {
            btn.innerHTML = '<i class="bi bi-arrow-clockwise me-1"></i>Fetch';
            btn.disabled = false;
            btn.classList.remove('loading');
        }, 2000);
        alert('抓取失败: ' + e.message);
    }
}

// 初始化产品图表
function initProductCharts(data) {
    const commonOptions = {
        responsive: true,
        scales: { y: { beginAtZero: true } }
    };

    // 价格图表
    new Chart(document.getElementById('price-chart').getContext('2d'), {
        type: 'line',
        data: {
            labels: (data.timestamps || []).map(ts => formatDateShort(ts)),
            datasets: [{
                label: '价格 ($)',
                data: data.price || [],
                borderColor: 'rgb(40, 167, 69)',
                backgroundColor: 'rgba(40, 167, 69, 0.1)',
                fill: true,
                tension: 0.4,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        },
        options: {
            ...commonOptions,
            plugins: {
                legend: { display: true },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `价格: $${ctx.parsed.y.toFixed(2)}`
                    }
                }
            }
        }
    });

    // BSR图表 (数值越小排名越好，所以Y轴反转)
    new Chart(document.getElementById('bsr-chart').getContext('2d'), {
        type: 'line',
        data: {
            labels: (data.timestamps || []).map(ts => formatDateShort(ts)),
            datasets: [{
                label: 'BSR排名',
                data: data.bsr || [],
                borderColor: 'rgb(255, 193, 7)',
                backgroundColor: 'rgba(255, 193, 7, 0.1)',
                fill: true,
                tension: 0.4,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        },
        options: {
            ...commonOptions,
            scales: {
                y: {
                    beginAtZero: false,
                    reverse: true,  // BSR越小越好，反转Y轴
                    title: { display: true, text: '排名 (越小越好)' }
                }
            },
            plugins: {
                legend: { display: true },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `排名: #${ctx.parsed.y.toLocaleString()}`
                    }
                }
            }
        }
    });

    // 销量图表
    new Chart(document.getElementById('sales-chart').getContext('2d'), {
        type: 'line',
        data: {
            labels: (data.timestamps || []).map(ts => formatDateShort(ts)),
            datasets: [{
                label: '日销量估算',
                data: data.est_daily || [],
                borderColor: 'rgb(32, 201, 151)',
                backgroundColor: 'rgba(32, 201, 151, 0.1)',
                fill: true,
                tension: 0.4,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        },
        options: {
            ...commonOptions,
            plugins: {
                legend: { display: true },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `销量: ${ctx.parsed.y.toFixed(1)} 件/天`
                    }
                }
            }
        }
    });
}

// 删除产品
async function deleteProduct(productId) {
    if (!confirm('Are you sure?')) return;

    try {
        await fetch(`${API_BASE}/products/${productId}`, { method: 'DELETE' });
        loadProducts();
    } catch (err) {
        console.error('Delete failed:', err);
        alert('Delete failed');
    }
}

// 计算机会评分
async function calculateOpportunityScore(productId) {
    try {
        const response = await fetch(`${API_BASE}/products/${productId}/analysis`);
        const result = await response.json();

        if (result.ok && result.data.analysis) {
            const score = result.data.analysis.total_score || 0;
            const scoreEl = document.getElementById(`score-${productId}`);

            if (scoreEl) {
                // 根据分数设置颜色
                let badgeClass = 'bg-secondary';
                if (score >= 80) badgeClass = 'bg-success';
                else if (score >= 60) badgeClass = 'bg-warning';
                else if (score >= 40) badgeClass = 'bg-info';
                else badgeClass = 'bg-danger';

                scoreEl.className = `badge ${badgeClass}`;
                scoreEl.textContent = score.toFixed(0);
                scoreEl.title = `机会评分: ${score.toFixed(1)}/100`;
            }
        }
    } catch (err) {
        console.error('Calculate score failed:', err);
        const scoreEl = document.getElementById(`score-${productId}`);
        if (scoreEl) {
            scoreEl.className = 'badge bg-secondary';
            scoreEl.textContent = 'N/A';
        }
    }
}

// 初始化数据模式切换功能
function initDataModeToggle() {
    const toggle = document.getElementById('data-mode-switch');
    const label = document.getElementById('data-mode-label');
    const badge = document.getElementById('data-mode-badge');
    const desc = document.getElementById('data-mode-desc');

    if (toggle) {
        // 设置初始状态
        updateDataModeUI();

        // 监听切换事件
        toggle.addEventListener('change', () => {
            dataMode = toggle.checked ? 'live' : 'mock';
            updateDataModeUI();
            // 重新加载产品列表以更新按钮显示
            loadProducts();
        });
    }
}

// 更新数据模式UI
function updateDataModeUI() {
    const toggle = document.getElementById('data-mode-switch');
    const label = document.getElementById('data-mode-label');
    const badge = document.getElementById('data-mode-badge');
    const desc = document.getElementById('data-mode-desc');

    if (dataMode === 'live') {
        toggle.checked = true;
        label.textContent = '真实数据模式';
        badge.textContent = 'LIVE';
        badge.className = 'badge bg-success';
        desc.textContent = '当前使用真实Amazon数据，支持实时抓取';
    } else {
        toggle.checked = false;
        label.textContent = 'Mock数据模式';
        badge.textContent = 'MOCK';
        badge.className = 'badge bg-secondary';
        desc.textContent = '当前使用模拟数据，仅用于UI演示';
    }
}
