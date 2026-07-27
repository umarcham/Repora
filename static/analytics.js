document.addEventListener('DOMContentLoaded', function () {
    fetchAnalyticsData();

    // Table sorting logic
    document.querySelectorAll('th[data-sort]').forEach(th => {
        th.addEventListener('click', () => {
            const table = th.closest('table');
            const tbody = table.querySelector('tbody');
            const rows = Array.from(tbody.querySelectorAll('tr'));
            const index = Array.from(th.parentElement.children).indexOf(th);
            const type = th.dataset.sort;
            const isAsc = th.classList.contains('asc');

            rows.sort((a, b) => {
                const valA = a.children[index].innerText;
                const valB = b.children[index].innerText;

                if (type === 'name' || type === 'date') {
                    return isAsc ? valB.localeCompare(valA) : valA.localeCompare(valB);
                } else {
                    return isAsc ? parseFloat(valB) - parseFloat(valA) : parseFloat(valA) - parseFloat(valB);
                }
            });

            th.classList.toggle('asc', !isAsc);
            tbody.append(...rows);
        });
    });

    // Search logic
    document.getElementById('report-search').addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase();
        document.querySelectorAll('#metrics-body tr').forEach(row => {
            const name = row.children[0].innerText.toLowerCase();
            row.style.display = name.includes(query) ? '' : 'none';
        });
    });

    // Profile Dropdown Toggle
    const profileTrigger = document.getElementById('profile-trigger');
    const profileDropdown = document.getElementById('profile-dropdown');

    if (profileTrigger && profileDropdown) {
        profileTrigger.addEventListener('click', (e) => {
            e.stopPropagation();
            profileDropdown.classList.toggle('show');
        });

        document.addEventListener('click', (e) => {
            if (!profileTrigger.contains(e.target)) {
                profileDropdown.classList.remove('show');
            }
        });
    }
});

async function fetchAnalyticsData() {
    try {
        const response = await fetch('/api/analytics');
        const data = await response.json();

        updateSummary(data.summary);
        initCharts(data.charts);
        updateInsights(data.insights, data.report_details);
        renderTable(data.report_details);
        updateSnapshot(data.report_details);

    } catch (error) {
        console.error('Analytics Fetch Error:', error);
    }
}

function updateSummary(summary) {
    document.getElementById('stat-total-pages').innerText = summary.total_pages;
    document.getElementById('stat-avg-pages').innerText = summary.avg_pages;
    document.getElementById('stat-avg-time').innerText = summary.avg_gen_time;
    document.getElementById('stat-success-rate').innerText = summary.success_rate + '%';
}

function initCharts(charts) {
    const ctxLine = document.getElementById('chart-pages-time').getContext('2d');
    const ctxBar = document.getElementById('chart-credits-report').getContext('2d');
    const ctxDonut = document.getElementById('chart-success-failure').getContext('2d');

    // Smooth Line Chart (Pages Generated)
    new Chart(ctxLine, {
        type: 'line',
        data: {
            labels: Object.keys(charts.daily_pages),
            datasets: [{
                label: 'Pages',
                data: Object.values(charts.daily_pages),
                borderColor: '#059669',
                borderWidth: 2,
                tension: 0.4,
                pointRadius: 0,
                fill: true,
                backgroundColor: 'rgba(5, 150, 105, 0.05)'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { beginAtZero: true, grid: { color: '#F3F4F6' } },
                x: { grid: { display: false } }
            }
        }
    });

    // Bar Chart (Credits per Report)
    new Chart(ctxBar, {
        type: 'bar',
        data: {
            labels: charts.credits_data.map((_, i) => `R${i + 1}`),
            datasets: [{
                label: 'Credits',
                data: charts.credits_data,
                backgroundColor: '#111827',
                borderRadius: 4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                y: { beginAtZero: true, grid: { color: '#F3F4F6' } },
                x: { grid: { display: false } }
            }
        }
    });

    // Donut Chart (Success vs Failure)
    new Chart(ctxDonut, {
        type: 'doughnut',
        data: {
            labels: ['Success', 'Failure'],
            datasets: [{
                data: charts.success_failure,
                backgroundColor: ['#059669', '#E5E7EB'],
                borderWidth: 0,
                cutout: '80%'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: 'bottom', labels: { boxWidth: 12, usePointStyle: true } } }
        }
    });
}

function updateInsights(insights, reports) {
    document.getElementById('insight-credits-page').innerText = insights.credits_per_page;
    document.getElementById('insight-longest').innerText = insights.longest_report + ' pages';
    document.getElementById('insight-fastest').innerText = insights.fastest_gen + ' min';
    document.getElementById('insight-ai-ratio').innerText = insights.ai_ratio + '%';
}

function renderTable(reports) {
    const tbody = document.getElementById('metrics-body');
    tbody.innerHTML = reports.map(r => `
        <tr>
            <td style="font-weight: 600;">${r.name}</td>
            <td>${r.pages}</td>
            <td>${r.gen_time}m</td>
            <td>${r.credits}</td>
            <td>${r.diagrams ? '✔' : '✖'}</td>
            <td>
                <div style="display: flex; align-items: center; gap: 8px;">
                    <div style="flex: 1; height: 6px; background: #E5E7EB; border-radius: 3px; overflow: hidden;">
                        <div style="width: ${r.compliance}%; height: 100%; background: ${r.compliance === 100 ? '#059669' : '#F59E0B'};"></div>
                    </div>
                    <span>${r.compliance}%</span>
                </div>
            </td>
            <td>${r.date}</td>
        </tr>
    `).join('');
}

function updateSnapshot(reports) {
    const last7Days = reports.filter(r => {
        const d = new Date(r.date);
        const now = new Date();
        return (now - d) / (1000 * 60 * 60 * 24) <= 7;
    });

    document.getElementById('snap-created').innerText = last7Days.length;
    document.getElementById('snap-completed').innerText = reports.filter(r => r.compliance === 100).length;
    document.getElementById('snap-drafts').innerText = reports.filter(r => r.compliance < 100).length;
}
