document.addEventListener('DOMContentLoaded', () => {
    // 1. Sidebar Profile Dropdown Interactivity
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

    // 2. Form Submission Simulations
    const saveAccountBtn = document.getElementById('save-account');
    if (saveAccountBtn) {
        saveAccountBtn.addEventListener('click', () => {
            const originalText = saveAccountBtn.innerText;
            saveAccountBtn.innerText = 'Saving...';
            saveAccountBtn.disabled = true;

            setTimeout(() => {
                saveAccountBtn.innerText = 'Changes Saved!';
                saveAccountBtn.style.backgroundColor = '#059669'; // Success green

                setTimeout(() => {
                    saveAccountBtn.innerText = originalText;
                    saveAccountBtn.style.backgroundColor = '';
                    saveAccountBtn.disabled = false;
                }, 2000);
            }, 800);
        });
    }

    // 3. Confirmation Modal Logic
    const modal = document.getElementById('modal-overlay');
    const modalTitle = document.getElementById('modal-title');
    const modalDesc = document.getElementById('modal-desc');
    const modalCancel = document.getElementById('modal-cancel');
    const modalConfirm = document.getElementById('modal-confirm');
    const confirmInputContainer = document.getElementById('confirmation-input-container');
    const confirmInput = document.getElementById('confirm-input');
    const confirmStringSpan = document.getElementById('confirm-string');

    let currentAction = null;

    const openModal = (title, desc, confirmStr = null) => {
        modalTitle.innerText = title;
        modalDesc.innerText = desc;
        currentAction = confirmStr;

        if (confirmStr) {
            confirmInputContainer.style.display = 'block';
            confirmStringSpan.innerText = confirmStr;
            confirmInput.value = '';
            confirmInput.placeholder = `Type ${confirmStr}`;
            modalConfirm.disabled = true;
        } else {
            confirmInputContainer.style.display = 'none';
            modalConfirm.disabled = false;
        }

        modal.classList.add('show');
    };

    const closeModal = () => {
        modal.classList.remove('show');
    };

    modalCancel.addEventListener('click', closeModal);

    confirmInput.addEventListener('input', (e) => {
        if (currentAction && e.target.value === currentAction) {
            modalConfirm.disabled = false;
        } else if (currentAction) {
            modalConfirm.disabled = true;
        }
    });

    modalConfirm.addEventListener('click', () => {
        alert('Action processed successfully (Demo)');
        closeModal();
    });

    // Danger Zone Triggers
    document.getElementById('init-delete-reports')?.addEventListener('click', () => {
        openModal(
            'Delete all reports?',
            'This will permanently remove every report and revision in your workspace. This action cannot be reversed.',
            'DELETE ALL'
        );
    });

    document.getElementById('init-delete-workspace')?.addEventListener('click', () => {
        openModal(
            'Delete Workspace?',
            'You are about to delete "Sufiyan\'s studio". All documents and member access will be permanently revoked.',
            'DELETE STUDIO'
        );
    });

    document.getElementById('init-delete-account-final')?.addEventListener('click', () => {
        openModal(
            'Permanently Delete Account?',
            'We are sorry to see you go. This will delete your profile, subscription data, and history forever.',
            'DELETE MY ACCOUNT'
        );
    });

    // Sidebar creation button link check
    const createBtn = document.querySelector('.btn-sidebar-create');
    if (createBtn) {
        createBtn.addEventListener('click', (e) => {
            console.log('Navigating to app draft creation...');
        });
    }
});
