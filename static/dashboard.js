import { auth, onAuthStateChanged, signOut } from "/static/js/firebase-config.js";

async function getAuthHeader() {
    const user = auth.currentUser;
    if (user) {
        const token = await user.getIdToken();
        return { 'Authorization': `Bearer ${token}` };
    }
    return {};
}

onAuthStateChanged(auth, async (user) => {
    if (user) {
        console.log("Authenticated as:", user.email);
        initDashboard();
    } else {
        // Redirect to landing if not authenticated
        if (window.location.pathname !== '/') {
            window.location.href = "/";
        }
    }
});

async function initDashboard() {
    const grid = document.getElementById('document-grid');
    const searchInput = document.getElementById('doc-search');
    let allDocuments = [];

    async function fetchUserCredits() {
        try {
            const headers = await getAuthHeader();
            const response = await fetch('/user/me', { headers });
            if (response.ok) {
                const data = await response.json();
                const badge = document.getElementById('stats-credits');
                if (badge) {
                    badge.textContent = data.credits;
                }
            }
        } catch (error) {
            console.error('Failed to fetch credits:', error);
        }
    }

    async function fetchDocuments() {
        try {
            const headers = await getAuthHeader();
            const response = await fetch('/documents', { headers });

            if (!response.ok) {
                if (response.status === 401) window.location.href = "/";
                throw new Error('Unauthorized or server error');
            }

            allDocuments = await response.json();

            // Update Activity Pulse Metrics
            const totalReportsElem = document.getElementById('stats-total');
            if (totalReportsElem) {
                totalReportsElem.textContent = allDocuments.length;
            }

            renderDocuments(allDocuments);
        } catch (error) {
            console.error('Failed to fetch documents:', error);
            grid.innerHTML = '<div class="status-bar"><h3>Failed to load documents. Please sign in again.</h3></div>';
        }
    }

    function renderDocuments(docs) {
        if (docs.length === 0) {
            grid.innerHTML = '<div class="status-bar"><h3>No reports found. Create your first one to get started!</h3></div>';
            return;
        }

        grid.innerHTML = docs.map(doc => {
            const topic = doc.metadata?.topic || 'Untitled Report';
            const type = doc.metadata?.type || 'General Report';
            const date = doc.last_edit ? new Date(doc.last_edit * 1000).toLocaleDateString(undefined, {
                month: 'short', day: 'numeric', year: 'numeric'
            }) : 'Unknown date';

            return `
                <div class="doc-card" data-id="${doc.id}">
                    <div class="doc-type-icon">
                        <svg width="24" height="24" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path></svg>
                    </div>
                    <h3 class="doc-title">${topic}</h3>
                    <p class="doc-desc">${type} • ID: ${doc.id}</p>
                    <div class="doc-footer">
                        <span style="font-size: 0.75rem; color: #9CA3AF; font-weight: 500;">Edited ${date}</span>
                        <div class="doc-actions">
                            <a href="/app?doc_id=${doc.id}" class="btn-action" title="Edit Report">
                                <svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"></path></svg>
                            </a>
                            <a href="/doc/${doc.id}/download/latest" class="btn-action" target="_blank" title="Download DOCX">
                                <svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a2 2 0 002 2h12a2 2 0 002-2v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path></svg>
                            </a>
                            <button class="btn-action delete" onclick="window.confirmDelete('${doc.id}')" title="Delete Report">
                                <svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path></svg>
                            </button>
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    }

    window.confirmDelete = async (docId) => {
        if (confirm('Are you sure you want to delete this report? This action cannot be undone.')) {
            try {
                const headers = await getAuthHeader();
                const res = await fetch(`/doc/${docId}`, {
                    method: 'DELETE',
                    headers
                });
                if (res.ok) {
                    allDocuments = allDocuments.filter(d => d.id !== docId);
                    renderDocuments(allDocuments);
                } else {
                    alert('Failed to delete creation.');
                }
            } catch (error) {
                console.error('Delete failed:', error);
                alert('An error occurred while deleting.');
            }
        }
    };

    if (searchInput) {
        searchInput.addEventListener('input', (e) => {
            const query = e.target.value.toLowerCase();
            const filtered = allDocuments.filter(doc => {
                const topic = (doc.metadata?.topic || '').toLowerCase();
                const type = (doc.metadata?.type || '').toLowerCase();
                return topic.includes(query) || type.includes(query) || doc.id.includes(query);
            });
            renderDocuments(filtered);
        });
    }

    fetchUserCredits();
    fetchDocuments();
}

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
