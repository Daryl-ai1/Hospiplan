const API_BASE = window.location.origin;
const API = {
    staff: '/api/staff/',
    shifts: '/api/shifts/',
    absences: '/api/absences/',
    assignments: '/api/assignments/',
    careUnits: '/api/care-units/',
    shiftTypes: '/api/shift-types/',
};

function showMessage(container, text, type = 'error') {
    if (!container) return;
    container.textContent = text;
    container.className = `message ${type}`;
}

function clearMessage(container) {
    if (!container) return;
    container.textContent = '';
    container.className = 'message';
}

async function fetchJson(url, options = {}) {
    const response = await fetch(url, {
        headers: {
            'Content-Type': 'application/json',
        },
        ...options,
    });
    const body = await response.json().catch(() => null);
    if (!response.ok) {
        return Promise.reject({status: response.status, body});
    }
    return body;
}

function formatDateTime(value) {
    if (!value) return '';
    const d = new Date(value);
    return d.toLocaleString('fr-FR', {year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit'});
}

function initStaffPage() {
    const tableBody = document.getElementById('staff-table-body');
    const message = document.getElementById('staff-message');
    const formContainer = document.getElementById('staff-form-container');
    const form = document.getElementById('staff-form');
    const addBtn = document.getElementById('add-staff-btn');
    const cancelBtn = document.getElementById('staff-cancel-btn');

    const idInput = document.getElementById('staff-id');
    const firstNameInput = document.getElementById('staff-first-name');
    const lastNameInput = document.getElementById('staff-last-name');
    const emailInput = document.getElementById('staff-email');
    const phoneInput = document.getElementById('staff-phone');
    const activeInput = document.getElementById('staff-active');
    const title = document.getElementById('staff-form-title');

    function resetForm() {
        idInput.value = '';
        firstNameInput.value = '';
        lastNameInput.value = '';
        emailInput.value = '';
        phoneInput.value = '';
        activeInput.checked = true;
        title.textContent = 'Ajouter un soignant';
        formContainer.classList.add('hidden');
        clearMessage(message);
    }

    function editStaff(staff) {
        idInput.value = staff.id;
        firstNameInput.value = staff.first_name;
        lastNameInput.value = staff.last_name;
        emailInput.value = staff.email;
        phoneInput.value = staff.phone || '';
        activeInput.checked = !!staff.is_active;
        title.textContent = 'Modifier un soignant';
        formContainer.classList.remove('hidden');
        clearMessage(message);
    }

    async function loadStaff() {
        tableBody.innerHTML = '<tr><td colspan="7">Chargement...</td></tr>';
        try {
            const data = await fetchJson(API.staff);
            tableBody.innerHTML = data.map(staff => {
                return `<tr>
                    <td>${staff.id}</td>
                    <td>${staff.first_name}</td>
                    <td>${staff.last_name}</td>
                    <td>${staff.email}</td>
                    <td>${staff.phone || ''}</td>
                    <td>${staff.is_active ? 'Oui' : 'Non'}</td>
                    <td>
                        <button class="action-btn" data-edit="${staff.id}">Modifier</button>
                        <button class="action-btn delete" data-delete="${staff.id}">Supprimer</button>
                    </td>
                </tr>`;
            }).join('');
        } catch (err) {
            tableBody.innerHTML = '<tr><td colspan="7">Impossible de charger les soignants.</td></tr>';
            showMessage(message, 'Erreur lors du chargement des soignants.', 'error');
        }
    }

    async function submitStaff(event) {
        event.preventDefault();
        clearMessage(message);
        const payload = {
            first_name: firstNameInput.value.trim(),
            last_name: lastNameInput.value.trim(),
            email: emailInput.value.trim(),
            phone: phoneInput.value.trim(),
            is_active: activeInput.checked,
        };
        const staffId = idInput.value;
        try {
            if (staffId) {
                await fetchJson(`${API.staff}${staffId}/`, {
                    method: 'PUT',
                    body: JSON.stringify(payload),
                });
                showMessage(message, 'Soignant modifié avec succès.', 'success');
            } else {
                await fetchJson(API.staff, {
                    method: 'POST',
                    body: JSON.stringify(payload),
                });
                showMessage(message, 'Soignant ajouté avec succès.', 'success');
            }
            resetForm();
            loadStaff();
        } catch (err) {
            const text = err.body && err.body.error ? err.body.error : 'Erreur lors de l’enregistrement.';
            showMessage(message, text, 'error');
        }
    }

    async function deleteStaff(staffId) {
        if (!confirm('Supprimer ce soignant ?')) return;
        try {
            await fetchJson(`${API.staff}${staffId}/`, {method:'DELETE'});
            showMessage(message, 'Soignant supprimé.', 'success');
            loadStaff();
        } catch (err) {
            const text = err.body && err.body.error ? err.body.error : 'Impossible de supprimer.';
            showMessage(message, text, 'error');
        }
    }

    addBtn.addEventListener('click', () => {
        resetForm();
        formContainer.classList.remove('hidden');
    });
    cancelBtn.addEventListener('click', resetForm);
    form.addEventListener('submit', submitStaff);
    tableBody.addEventListener('click', event => {
        const editId = event.target.dataset.edit;
        const deleteId = event.target.dataset.delete;
        if (editId) {
            fetchJson(`${API.staff}${editId}/`).then(editStaff).catch(() => showMessage(message, 'Impossible de charger le soignant.', 'error'));
        }
        if (deleteId) {
            deleteStaff(deleteId);
        }
    });

    resetForm();
    loadStaff();
}

function initShiftsPage() {
    const tableBody = document.getElementById('shifts-table-body');
    const message = document.getElementById('shifts-message');
    const refresh = document.getElementById('refresh-shifts-btn');

    async function loadShifts() {
        tableBody.innerHTML = '<tr><td colspan="7">Chargement...</td></tr>';
        try {
            const data = await fetchJson(API.shifts);
            if (!data.length) {
                tableBody.innerHTML = '<tr><td colspan="7">Aucun poste disponible.</td></tr>';
                return;
            }
            tableBody.innerHTML = data.map(shift => {
                return `<tr>
                    <td>${shift.id}</td>
                    <td>${shift.care_unit_name || shift.care_unit_id}</td>
                    <td>${shift.shift_type_name || shift.shift_type_id}</td>
                    <td>${formatDateTime(shift.start_datetime)}</td>
                    <td>${formatDateTime(shift.end_datetime)}</td>
                    <td>${shift.min_staff}</td>
                    <td>${shift.max_staff}</td>
                </tr>`;
            }).join('');
        } catch (err) {
            tableBody.innerHTML = '<tr><td colspan="7">Erreur de chargement.</td></tr>';
            showMessage(message, 'Impossible de charger les postes.', 'error');
        }
    }

    refresh.addEventListener('click', () => {
        clearMessage(message);
        loadShifts();
    });
    loadShifts();
}

function initAssignmentPage() {
    const staffSelect = document.getElementById('assignment-staff');
    const shiftSelect = document.getElementById('assignment-shift');
    const form = document.getElementById('assignment-form');
    const message = document.getElementById('assignment-message');

    async function loadOptions() {
        staffSelect.innerHTML = '<option value="">Chargement...</option>';
        shiftSelect.innerHTML = '<option value="">Chargement...</option>';
        try {
            const [staffData, shiftData] = await Promise.all([
                fetchJson(API.staff),
                fetchJson(API.shifts),
            ]);
            staffSelect.innerHTML = '<option value="">Sélectionner un soignant</option>' + staffData.map(staff => `<option value="${staff.id}">${staff.first_name} ${staff.last_name}</option>`).join('');
            shiftSelect.innerHTML = '<option value="">Sélectionner un poste</option>' + shiftData.map(shift => `<option value="${shift.id}">#${shift.id} | ${shift.care_unit_name || shift.care_unit_id} | ${shift.shift_type_name || shift.shift_type_id} | ${formatDateTime(shift.start_datetime)}</option>`).join('');
        } catch (err) {
            showMessage(message, 'Impossible de charger les listes pour l’affectation.', 'error');
        }
    }

    async function submitAssignment(event) {
        event.preventDefault();
        clearMessage(message);
        const staffId = staffSelect.value;
        const shiftId = shiftSelect.value;
        if (!staffId || !shiftId) {
            showMessage(message, 'Veuillez sélectionner un soignant et un poste.', 'error');
            return;
        }
        try {
            await fetchJson(API.assignments, {
                method: 'POST',
                body: JSON.stringify({staff_id: parseInt(staffId, 10), shift_id: parseInt(shiftId, 10)}),
            });
            showMessage(message, 'Affectation créée avec succès.', 'success');
        } catch (err) {
            const errors = err.body && err.body.errors ? err.body.errors : [err.body && err.body.error ? err.body.error : 'Erreur lors de la création.'];
            showMessage(message, errors.join(' '), 'error');
        }
    }

    form.addEventListener('submit', submitAssignment);
    loadOptions();
}

function initShiftCreatePage() {
    const careUnitSelect = document.getElementById('shift-care-unit');
    const shiftTypeSelect = document.getElementById('shift-type');
    const form = document.getElementById('shift-create-form');
    const message = document.getElementById('shift-create-message');
    let availableShiftTypes = [];

    function setDefaultShiftTypeOptions() {
        shiftTypeSelect.innerHTML = '<option value="">Sélectionner un type de garde</option>' +
            '<option value="jour">Garde de jour</option>' +
            '<option value="nuit">Garde de nuit</option>';
    }

    async function loadOptions() {
        careUnitSelect.innerHTML = '<option value="">Chargement...</option>';
        setDefaultShiftTypeOptions();
        try {
            const [careUnits, shiftTypes] = await Promise.all([
                fetchJson(API.careUnits),
                fetchJson(API.shiftTypes),
            ]);
            availableShiftTypes = shiftTypes;
            careUnitSelect.innerHTML = '<option value="">Sélectionner une unité</option>' + careUnits.map(cu => `<option value="${cu.id}">${cu.name}</option>`).join('');
            if (shiftTypes.length) {
                shiftTypeSelect.innerHTML = '<option value="">Sélectionner un type de garde</option>' + shiftTypes.map(st => `<option value="${st.id}">${st.name}</option>`).join('');
            } else {
                setDefaultShiftTypeOptions();
            }
        } catch (err) {
            showMessage(message, 'Impossible de charger les listes de création de poste.', 'error');
            careUnitSelect.innerHTML = '<option value="">Sélectionner une unité</option>';
            setDefaultShiftTypeOptions();
        }
    }

    async function submitShift(event) {
        event.preventDefault();
        clearMessage(message);
        const careUnitId = parseInt(careUnitSelect.value, 10);
        let shiftTypeId = parseInt(shiftTypeSelect.value, 10);
        const selectedShiftType = shiftTypeSelect.value;
        if (Number.isNaN(shiftTypeId)) {
            const lowered = selectedShiftType.toLowerCase();
            const matched = availableShiftTypes.find(st => st.name.toLowerCase().includes(lowered) || st.name.toLowerCase().includes('jour') && lowered === 'jour' || st.name.toLowerCase().includes('nuit') && lowered === 'nuit');
            if (matched) {
                shiftTypeId = matched.id;
            }
        }
        const payload = {
            care_unit_id: careUnitId,
            shift_type_id: shiftTypeId,
            start_datetime: document.getElementById('shift-start').value,
            end_datetime: document.getElementById('shift-end').value,
            min_staff: parseInt(document.getElementById('shift-min').value, 10),
            max_staff: parseInt(document.getElementById('shift-max').value, 10),
        };
        if (!payload.care_unit_id || !payload.shift_type_id) {
            showMessage(message, 'Veuillez sélectionner une unité et un type de garde valide.', 'error');
            return;
        }
        try {
            await fetchJson(API.shifts, {
                method: 'POST',
                body: JSON.stringify(payload),
            });
            showMessage(message, 'Poste créé avec succès.', 'success');
            form.reset();
        } catch (err) {
            const text = err.body && err.body.error ? err.body.error : 'Erreur lors de la création du poste.';
            showMessage(message, text, 'error');
        }
    }

    form.addEventListener('submit', submitShift);
    loadOptions();
}

function initPlanningPage() {
    const tableBody = document.getElementById('planning-table-body');
    const message = document.getElementById('planning-message');
    const refresh = document.getElementById('refresh-planning-btn');

    async function loadPlanning() {
        tableBody.innerHTML = '<tr><td colspan="7">Chargement...</td></tr>';
        try {
            const [assignments, staffData, shiftData] = await Promise.all([
                fetchJson(API.assignments),
                fetchJson(API.staff),
                fetchJson(API.shifts),
            ]);
            const staffMap = Object.fromEntries(staffData.map(s => [s.id, `${s.first_name} ${s.last_name}`]));
            const shiftMap = Object.fromEntries(shiftData.map(shift => [shift.id, shift]));
            if (!assignments.length) {
                tableBody.innerHTML = '<tr><td colspan="7">Aucune affectation pour le moment.</td></tr>';
                return;
            }
            tableBody.innerHTML = assignments.map(assign => {
                const shift = shiftMap[assign.shift_id];
                return `<tr>
                    <td>${assign.id}</td>
                    <td>${staffMap[assign.staff_id] || assign.staff_id}</td>
                    <td>${shift ? shift.id : assign.shift_id}</td>
                    <td>${shift ? (shift.care_unit_name || shift.care_unit_id) : ''}</td>
                    <td>${shift ? (shift.shift_type_name || shift.shift_type_id) : ''}</td>
                    <td>${shift ? formatDateTime(shift.start_datetime) : ''}</td>
                    <td>${shift ? formatDateTime(shift.end_datetime) : ''}</td>
                </tr>`;
            }).join('');
        } catch (err) {
            tableBody.innerHTML = '<tr><td colspan="7">Erreur de chargement.</td></tr>';
            showMessage(message, 'Impossible de charger le planning.', 'error');
        }
    }

    refresh.addEventListener('click', () => {
        clearMessage(message);
        loadPlanning();
    });
    loadPlanning();
}

function initPage() {
    const pageId = document.body.id;
    if (pageId === 'staff-page') initStaffPage();
    if (pageId === 'shifts-page') initShiftsPage();
    if (pageId === 'shift-create-page') initShiftCreatePage();
    if (pageId === 'assignment-page') initAssignmentPage();
    if (pageId === 'planning-page') initPlanningPage();
}

window.addEventListener('DOMContentLoaded', initPage);
