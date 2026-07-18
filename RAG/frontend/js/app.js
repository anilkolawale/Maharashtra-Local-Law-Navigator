const API_BASE = (window.location.origin.includes("file:") || window.location.port === "8080")
    ? "http://127.0.0.1:8000/api"
    : `${window.location.origin}/api`;

// --- State Variables ---
let mediaRecorder = null;
let audioChunks = [];
let isRecording = false;
let adminToken = sessionStorage.getItem("admin_token") || null;

// Language map mapping dropdowns to API codes
const langMap = {
    "en": "en-IN",
    "hi": "hi-IN",
    "mr": "mr-IN"
};

// --- DOM References ---
const langSelect = document.getElementById("lang-select");
const jurisdictionSelect = document.getElementById("jurisdiction-select");
const kSlider = document.getElementById("k-slider");
const kVal = document.getElementById("k-val");

const queryTextarea = document.getElementById("query-textarea");
const btnSearch = document.getElementById("btn-search");
const btnRecord = document.getElementById("btn-record");
const recordPulse = document.getElementById("record-pulse");

const querySpinner = document.getElementById("query-spinner");
const speechInfo = document.getElementById("speech-recognition-info");
const speechTranscriptText = document.getElementById("speech-transcript-text");
const queryResults = document.getElementById("query-results-container");
const analysisAnswer = document.getElementById("analysis-answer");
const sourceDocsList = document.getElementById("source-documents-list");

const tabBtns = document.querySelectorAll(".tab-btn");
const tabPanels = document.querySelectorAll(".tab-panel");

// Browse database DOM elements
const browseCat = document.getElementById("browse-cat");
const browseJur = document.getElementById("browse-jur");
const browseSearch = document.getElementById("browse-search");
const browseCountLabel = document.getElementById("browse-count-label");
const browseSpinner = document.getElementById("browse-spinner");
const browseRecordsList = document.getElementById("browse-records-list");

// Admin diagnostics DOM elements
const statusGemini = document.getElementById("status-gemini");
const statusSqlite = document.getElementById("status-sqlite");
const statusFaiss = document.getElementById("status-faiss");
const statusRecords = document.getElementById("status-records");
const btnRebuild = document.getElementById("btn-rebuild");
const rebuildSpinner = document.getElementById("rebuild-spinner");



// --- Initialization ---
document.addEventListener("DOMContentLoaded", () => {
    // 0. Set initial admin tab state
    checkAdminAuthState();

    // 1. Update k-slider display val
    kSlider.addEventListener("input", (e) => {
        kVal.textContent = e.target.value;
    });

    // 2. Initialize Navigation Tabs
    tabBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            tabBtns.forEach(b => b.classList.remove("active"));
            tabPanels.forEach(p => p.classList.remove("active"));
            
            btn.classList.add("active");
            const targetTab = btn.getAttribute("data-tab");
            document.getElementById(targetTab).classList.add("active");

            // Load contextual tab data
            if (targetTab === "tab-browse") {
                loadAllRecords();
            } else if (targetTab === "tab-admin") {
                if (checkAdminAuthState()) {
                    runDiagnostics();
                    loadCrudTableList();
                }
            }
        });
    });

    // 3. Bind Search Interactions
    btnSearch.addEventListener("click", performTextSearch);
    btnRecord.addEventListener("click", toggleVoiceRecording);

    // 4. Bind Browse Filters
    browseCat.addEventListener("change", filterBrowseRecords);
    browseJur.addEventListener("change", filterBrowseRecords);
    browseSearch.addEventListener("input", debounce(filterBrowseRecords, 400));

    // 5. Bind Rebuild
    btnRebuild.addEventListener("click", rebuildIndex);

    // 6. Bind Admin CRUD Actions
    document.getElementById("crud-law-form").addEventListener("submit", handleCrudFormSubmit);
    document.getElementById("btn-crud-cancel").addEventListener("click", cancelCrudEdit);
    document.getElementById("crud-list-search").addEventListener("input", filterCrudTableList);

    // 7. Bind Auth Buttons
    document.getElementById("btn-admin-login").addEventListener("click", handleAdminLogin);
    document.getElementById("btn-admin-logout").addEventListener("click", handleAdminLogout);
});

// --- Search Implementation ---

async function performTextSearch() {
    const query = queryTextarea.value.trim();
    if (!query) {
        alert("Please enter a question first.");
        return;
    }

    // Prepare inputs
    const k = parseInt(kSlider.value);
    const lang = langSelect.value;
    const jurisdiction = jurisdictionSelect.value;

    // Show loaders
    querySpinner.classList.remove("hidden");
    speechInfo.classList.add("hidden");
    queryResults.classList.add("hidden");

    try {
        const response = await fetch(`${API_BASE}/query`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ query, k, lang, jurisdiction })
        });

        if (!response.ok) {
            throw new Error(`Server returned error status ${response.status}`);
        }

        const data = await response.json();
        renderSearchResults(data);

    } catch (err) {
        console.error("Search failed:", err);
        alert(`Failed to perform query search: ${err.message}`);
    } finally {
        querySpinner.classList.add("hidden");
    }
}

// --- Voice Recording Implementations ---

function toggleVoiceRecording() {
    if (isRecording) {
        stopRecording();
    } else {
        startRecording();
    }
}

async function startRecording() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        alert("Your browser does not support microphone recording access.");
        return;
    }

    audioChunks = [];
    try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream);
        
        mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                audioChunks.push(event.data);
            }
        };

        mediaRecorder.onstop = () => {
            const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
            processVoiceQuery(audioBlob);
        };

        mediaRecorder.start();
        isRecording = true;
        
        // Update UI styling
        btnRecord.textContent = "⏹️ Stop & Search";
        btnRecord.className = "btn btn-record-recording";
        recordPulse.classList.remove("hidden");

    } catch (err) {
        console.error("Failed to start mic:", err);
        alert("Could not access microphone: " + err.message);
    }
}

function stopRecording() {
    if (mediaRecorder && isRecording) {
        mediaRecorder.stop();
        // Stop all audio streams
        mediaRecorder.stream.getTracks().forEach(track => track.stop());
        
        isRecording = false;

        // Reset UI styling
        btnRecord.textContent = "🎤 Speak Question";
        btnRecord.className = "btn btn-record-idle";
        recordPulse.classList.add("hidden");
    }
}

async function processVoiceQuery(audioBlob) {
    const languageCode = langMap[langSelect.value];
    const jurisdiction = jurisdictionSelect.value;
    const k = kSlider.value;

    // Show spinner
    querySpinner.classList.remove("hidden");
    speechInfo.classList.add("hidden");
    queryResults.classList.add("hidden");

    const formData = new FormData();
    formData.append("audio", audioBlob, "query_recording.webm");
    formData.append("language_code", languageCode);
    formData.append("jurisdiction", jurisdiction);
    formData.append("k", k);

    try {
        const response = await fetch(`${API_BASE}/voice-query`, {
            method: "POST",
            body: formData
        });

        if (!response.ok) {
            throw new Error(`Server returned error status ${response.status}`);
        }

        const data = await response.json();
        
        // Display speech results
        speechTranscriptText.textContent = `"${data.transcript}"`;
        speechInfo.classList.remove("hidden");

        renderSearchResults(data.result);

    } catch (err) {
        console.error("Voice search failed:", err);
        alert(`Failed to transcribe voice search: ${err.message}`);
    } finally {
        querySpinner.classList.add("hidden");
    }
}

function renderSearchResults(data) {
    analysisAnswer.innerHTML = data.answer;
    sourceDocsList.innerHTML = "";

    if (data.search_results && data.search_results.length > 0) {
        data.search_results.forEach(res => {
            const rec = res.record;
            const score = res.score;
            
            const card = document.createElement("div");
            card.className = "source-card";
            card.innerHTML = `
                <h4>📜 ${rec.title} (Match Distance: ${score.toFixed(4)})</h4>
                <div class="card-meta">
                    Category: <b>${rec.category}</b> | Jurisdiction: <b>${rec.jurisdiction}</b>
                </div>
                <p>${rec.description}</p>
                <div class="penalty-box">
                    ⚠️ <b>Penalty/Consequences:</b> ${rec.penalty}
                </div>
                <div class="card-footer-meta">
                    Act: <b>${rec.applicable_act}</b> | Authority: <b>${rec.authority}</b>
                </div>
            `;
            sourceDocsList.appendChild(card);
        });
    } else {
        sourceDocsList.innerHTML = `<p style="opacity: 0.6; font-style: italic;">No matching regulations retrieved.</p>`;
    }

    queryResults.classList.remove("hidden");
}

// --- Database Browser Functions ---

async function loadAllRecords() {
    browseSpinner.classList.remove("hidden");
    browseRecordsList.innerHTML = "";

    try {
        const response = await fetch(`${API_BASE}/laws`);
        if (!response.ok) throw new Error("Could not fetch database records");
        const data = await response.json();
        
        // Populate category & jurisdiction selects dynamically
        populateFilters(data.records);
        renderDatabaseRecords(data.records);

    } catch (err) {
        console.error("Failed to load records:", err);
        browseCountLabel.textContent = "Error loading database";
    } finally {
        browseSpinner.classList.add("hidden");
    }
}

function populateFilters(records) {
    // Collect unique category / jurisdiction entries
    const categories = new Set();
    const jurisdictions = new Set();
    
    records.forEach(r => {
        if (r.category) categories.add(r.category);
        if (r.jurisdiction) jurisdictions.add(r.jurisdiction);
    });

    // Save selected values to restore them
    const activeCat = browseCat.value;
    const activeJur = browseJur.value;

    // Reset Dropdowns
    browseCat.innerHTML = `<option value="All Categories">All Categories</option>`;
    browseJur.innerHTML = `<option value="All Jurisdictions">All Jurisdictions</option>`;

    Array.from(categories).sort().forEach(cat => {
        browseCat.innerHTML += `<option value="${cat}">${cat}</option>`;
    });

    // Seed all 36 districts of Maharashtra
    const maharashtraDistricts = [
        "Ahmednagar", "Akola", "Amravati", "Beed", "Bhandara", "Buldhana", "Chandrapur",
        "Chhatrapati Sambhajinagar", "Dharashiv", "Dhule", "Gadchiroli", "Gondia", "Hingoli",
        "Jalgaon", "Jalna", "Kolhapur", "Latur", "Mumbai City", "Mumbai Suburban", "Nagpur",
        "Nanded", "Nandurbar", "Nashik", "Palghar", "Parbhani", "Pune", "Raigad", "Ratnagiri",
        "Sangli", "Satara", "Sindhudurg", "Solapur", "Thane", "Wardha", "Washim", "Yavatmal"
    ];

    maharashtraDistricts.forEach(dist => {
        browseJur.innerHTML += `<option value="${dist}">${dist}</option>`;
    });

    // Append extra jurisdictions found in DB that are not in the districts list
    Array.from(jurisdictions).sort().forEach(jur => {
        if (jur && jur !== "All Jurisdictions" && !maharashtraDistricts.includes(jur)) {
            browseJur.innerHTML += `<option value="${jur}">${jur}</option>`;
        }
    });

    // Restore selected values if still valid
    if ([...categories].includes(activeCat)) browseCat.value = activeCat;
    
    const allValidJurs = ["All Jurisdictions", ...maharashtraDistricts, ...Array.from(jurisdictions)];
    if (allValidJurs.includes(activeJur)) browseJur.value = activeJur;
}

async function filterBrowseRecords() {
    browseSpinner.classList.remove("hidden");
    browseRecordsList.innerHTML = "";

    const category = browseCat.value;
    const jurisdiction = browseJur.value;
    const search = browseSearch.value.trim();

    // Construct url query parameters
    const params = new URLSearchParams();
    if (category !== "All Categories") params.append("category", category);
    if (jurisdiction !== "All Jurisdictions") params.append("jurisdiction", jurisdiction);
    if (search) params.append("search", search);

    try {
        const response = await fetch(`${API_BASE}/laws?${params.toString()}`);
        if (!response.ok) throw new Error("Failed filtering database");
        const data = await response.json();
        
        renderDatabaseRecords(data.records);

    } catch (err) {
        console.error("Filter failed:", err);
    } finally {
        browseSpinner.classList.add("hidden");
    }
}

function renderDatabaseRecords(records) {
    browseCountLabel.innerHTML = `Showing <b>${records.length}</b> records:`;
    browseRecordsList.innerHTML = "";

    if (records.length === 0) {
        browseRecordsList.innerHTML = `<p style="opacity:0.6; text-align:center; padding: 30px;">No matching records found.</p>`;
        return;
    }

    records.forEach(r => {
        const card = document.createElement("div");
        card.className = "source-card";
        card.innerHTML = `
            <h4>📜 ${r.title}</h4>
            <div class="card-meta">
                Category: <b>${r.category}</b> | Jurisdiction: <b>${r.jurisdiction}</b>
            </div>
            <p>${r.description}</p>
            <div class="penalty-box">
                ⚠️ <b>Penalty/Consequences:</b> ${r.penalty}
            </div>
            <div class="card-footer-meta">
                Act: <b>${r.applicable_act}</b> | Authority: <b>${r.authority}</b>
            </div>
        `;
        browseRecordsList.appendChild(card);
    });
}

// --- Admin Controls & Diagnostics ---

async function runDiagnostics() {
    try {
        const response = await fetch(`${API_BASE}/diagnostics`, {
            headers: { "X-Admin-Token": adminToken }
        });
        if (response.status === 401) {
            handleAdminLogout();
            return;
        }
        if (!response.ok) throw new Error("Status check failed");
        
        const data = await response.json();

        // Populate Diagnostics badges
        updateBadge(statusGemini, data.gemini_key_configured, "Configured", "Missing");
        updateBadge(statusSqlite, data.db_file_exists, `Found (${formatBytes(data.db_file_size)})`, "Missing");
        updateBadge(statusFaiss, data.index_files_configured, "Configured", "Missing/Outdated");
        
        statusRecords.textContent = `${data.records_count} records`;
        statusRecords.className = "badge badge-success";

    } catch (err) {
        console.error("Failed diagnostics:", err);
        statusGemini.textContent = "Error";
        statusGemini.className = "badge badge-error";
        statusSqlite.textContent = "Error";
        statusSqlite.className = "badge badge-error";
    }
}

function updateBadge(element, isSuccess, successText, errorText) {
    if (isSuccess) {
        element.textContent = successText;
        element.className = "badge badge-success";
    } else {
        element.textContent = errorText;
        element.className = "badge badge-error";
    }
}

async function rebuildIndex() {
    if (!confirm("Are you sure you want to force rebuild the index? This re-seeds SQLite and rebuilds FAISS embeddings.")) {
        return;
    }

    btnRebuild.disabled = true;
    rebuildSpinner.classList.remove("hidden");

    try {
        const response = await fetch(`${API_BASE}/rebuild-index`, {
            method: "POST",
            headers: { "X-Admin-Token": adminToken }
        });

        if (response.status === 401) {
            alert("Session expired or unauthorized. Please log in again.");
            handleAdminLogout();
            return;
        }

        if (!response.ok) throw new Error("Rebuild failed");
        const data = await response.json();

        alert(data.message);
        runDiagnostics();

    } catch (err) {
        console.error("Rebuild failed:", err);
        alert(`Failed to rebuild index files: ${err.message}`);
    } finally {
        btnRebuild.disabled = false;
        rebuildSpinner.classList.add("hidden");
    }
}

// --- Utility Helpers ---

function formatBytes(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// --- CRUD Operations ---

let cachedRecords = [];

async function loadCrudTableList() {
    const tableBody = document.getElementById("crud-table-body");
    tableBody.innerHTML = `<tr><td colspan="4" style="text-align:center; opacity:0.6;">Loading database records...</td></tr>`;

    try {
        const response = await fetch(`${API_BASE}/laws`);
        if (!response.ok) throw new Error("Could not fetch law records");
        const data = await response.json();
        cachedRecords = data.records || [];
        renderCrudTable(cachedRecords);
    } catch (err) {
        console.error("CRUD fetch failed:", err);
        tableBody.innerHTML = `<tr><td colspan="4" style="text-align:center; color:var(--danger);">Error loading records: ${err.message}</td></tr>`;
    }
}

function renderCrudTable(records) {
    const tableBody = document.getElementById("crud-table-body");
    tableBody.innerHTML = "";

    if (records.length === 0) {
        tableBody.innerHTML = `<tr><td colspan="4" style="text-align:center; opacity:0.6;">No database records match criteria.</td></tr>`;
        return;
    }

    records.forEach(r => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
            <td><b>${escapeHtml(r.title)}</b></td>
            <td><span class="badge" style="background-color:rgba(255,255,255,0.05);">${escapeHtml(r.category)}</span></td>
            <td><span class="badge badge-success">${escapeHtml(r.jurisdiction)}</span></td>
            <td class="crud-actions-col">
                <button class="btn btn-sm btn-edit" onclick="window.editCrudRecord(${r.id})"><i class="fa-solid fa-pen"></i></button>
                <button class="btn btn-sm btn-delete" onclick="window.deleteCrudRecord(${r.id})"><i class="fa-solid fa-trash-can"></i></button>
            </td>
        `;
        tableBody.appendChild(tr);
    });
}

function filterCrudTableList() {
    const searchVal = document.getElementById("crud-list-search").value.toLowerCase().trim();
    if (!searchVal) {
        renderCrudTable(cachedRecords);
        return;
    }
    const filtered = cachedRecords.filter(r => 
        (r.title && r.title.toLowerCase().includes(searchVal)) ||
        (r.category && r.category.toLowerCase().includes(searchVal)) ||
        (r.jurisdiction && r.jurisdiction.toLowerCase().includes(searchVal))
    );
    renderCrudTable(filtered);
}

function editCrudRecord(id) {
    const record = cachedRecords.find(r => r.id === id);
    if (!record) return;

    // Fill form
    document.getElementById("crud-record-id").value = record.id;
    document.getElementById("crud-title").value = record.title || "";
    document.getElementById("crud-category").value = record.category || "";
    document.getElementById("crud-jurisdiction").value = record.jurisdiction || "Maharashtra";
    document.getElementById("crud-act").value = record.applicable_act || "";
    document.getElementById("crud-authority").value = record.authority || "";
    document.getElementById("crud-description").value = record.description || "";
    document.getElementById("crud-penalty").value = record.penalty || "";

    // Update UI states
    document.getElementById("crud-form-title").innerHTML = `<i class="fa-solid fa-file-signature"></i> Edit Record (ID: ${record.id})`;
    document.getElementById("btn-crud-cancel").classList.remove("hidden");
    
    // Scroll form into view
    document.getElementById("crud-law-form").scrollIntoView({ behavior: 'smooth' });
}

function cancelCrudEdit() {
    // Reset Form
    document.getElementById("crud-record-id").value = "";
    document.getElementById("crud-law-form").reset();

    // Reset UI
    document.getElementById("crud-form-title").innerHTML = `<i class="fa-solid fa-file-signature"></i> Add New Record`;
    document.getElementById("btn-crud-cancel").classList.add("hidden");
}

async function handleCrudFormSubmit(event) {
    event.preventDefault();
    const recordId = document.getElementById("crud-record-id").value;
    
    const payload = {
        category: document.getElementById("crud-category").value.trim(),
        title: document.getElementById("crud-title").value.trim(),
        description: document.getElementById("crud-description").value.trim(),
        applicable_act: document.getElementById("crud-act").value.trim(),
        penalty: document.getElementById("crud-penalty").value.trim(),
        authority: document.getElementById("crud-authority").value.trim(),
        jurisdiction: document.getElementById("crud-jurisdiction").value
    };

    const submitBtn = document.getElementById("btn-crud-submit");
    const originalText = submitBtn.innerHTML;
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Saving...`;

    try {
        let response;
        if (recordId) {
            // Update PUT
            response = await fetch(`${API_BASE}/laws/${recordId}`, {
                method: "PUT",
                headers: { 
                    "Content-Type": "application/json",
                    "X-Admin-Token": adminToken
                },
                body: JSON.stringify(payload)
            });
        } else {
            // Create POST
            response = await fetch(`${API_BASE}/laws`, {
                method: "POST",
                headers: { 
                    "Content-Type": "application/json",
                    "X-Admin-Token": adminToken
                },
                body: JSON.stringify(payload)
            });
        }

        if (response.status === 401) {
            alert("Session expired or unauthorized. Please log in again.");
            handleAdminLogout();
            return;
        }

        if (!response.ok) {
            throw new Error(`Failed to save record: ${response.statusText}`);
        }

        const data = await response.json();
        alert(data.message || "Record saved successfully!");
        
        cancelCrudEdit();
        loadCrudTableList();
        runDiagnostics();

    } catch (err) {
        console.error("Save failed:", err);
        alert(`Error saving record: ${err.message}`);
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = originalText;
    }
}

async function deleteCrudRecord(id) {
    if (!confirm(`Are you sure you want to delete law record ID: ${id}? This will rebuild the vector index.`)) {
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/laws/${id}`, {
            method: "DELETE",
            headers: { "X-Admin-Token": adminToken }
        });

        if (response.status === 401) {
            alert("Session expired or unauthorized. Please log in again.");
            handleAdminLogout();
            return;
        }

        if (!response.ok) {
            throw new Error("Could not delete record from server");
        }

        const data = await response.json();
        alert(data.message || "Record deleted successfully!");
        
        loadCrudTableList();
        runDiagnostics();

    } catch (err) {
        console.error("Delete failed:", err);
        alert(`Failed to delete record: ${err.message}`);
    }
}

function escapeHtml(text) {
    if (!text) return "";
    return text
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}

// Bind to window to allow HTML onclick access
window.editCrudRecord = editCrudRecord;
window.deleteCrudRecord = deleteCrudRecord;
window.loadCrudTableList = loadCrudTableList;

// --- Admin Authentication Operations ---

function checkAdminAuthState() {
    const loginCard = document.getElementById("admin-login-card");
    const contentWrapper = document.getElementById("admin-content-wrapper");
    if (adminToken) {
        loginCard.classList.add("hidden");
        contentWrapper.classList.remove("hidden");
        return true;
    } else {
        loginCard.classList.remove("hidden");
        contentWrapper.classList.add("hidden");
        return false;
    }
}

async function handleAdminLogin() {
    const tokenInput = document.getElementById("admin-token-input");
    const token = tokenInput.value.trim();
    if (!token) {
        alert("Please enter a token passkey.");
        return;
    }

    const loginBtn = document.getElementById("btn-admin-login");
    loginBtn.disabled = true;
    loginBtn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Authenticating...`;

    try {
        const response = await fetch(`${API_BASE}/admin/verify`, {
            method: "POST",
            headers: {
                "X-Admin-Token": token
            }
        });

        if (!response.ok) {
            throw new Error("Invalid administrator token.");
        }

        adminToken = token;
        sessionStorage.setItem("admin_token", token);
        tokenInput.value = "";
        
        checkAdminAuthState();
        runDiagnostics();
        loadCrudTableList();

    } catch (err) {
        console.error("Authentication failed:", err);
        alert("Authentication failed: " + err.message);
    } finally {
        loginBtn.disabled = false;
        loginBtn.innerHTML = `<i class="fa-solid fa-lock-open"></i> Log In`;
    }
}

function handleAdminLogout() {
    adminToken = null;
    sessionStorage.removeItem("admin_token");
    checkAdminAuthState();
}


