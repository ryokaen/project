const profileSelect = document.querySelector("#profile-select");
const editor = document.querySelector("#editor");
const message = document.querySelector("#message");
const sensitivityInput = document.querySelector("#sensitivity");
const bindsBox = document.querySelector("#binds");
const extrasInput = document.querySelector("#extras");
let activeName = "";

function showMessage(text, isError = false) {
    message.textContent = text;
    message.classList.toggle("error", isError);
}

async function api(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(data.error || "Не удалось выполнить действие.");
    }
    return data;
}

function addBindRow(key = "", command = "") {
    const row = document.createElement("div");
    row.className = "bind-row";

    const keyInput = document.createElement("input");
    keyInput.placeholder = "Клавиша";
    keyInput.value = key;
    keyInput.setAttribute("aria-label", "Клавиша");

    const commandInput = document.createElement("input");
    commandInput.placeholder = "Команда CS2";
    commandInput.value = command;
    commandInput.setAttribute("aria-label", "Команда");

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.className = "remove-bind";
    removeButton.textContent = "Убрать";
    removeButton.addEventListener("click", () => row.remove());

    row.append(keyInput, commandInput, removeButton);
    bindsBox.append(row);
}

function readBinds() {
    const binds = {};
    const rows = bindsBox.querySelectorAll(".bind-row");
    for (const row of rows) {
        const key = row.children[0].value.trim().toLowerCase();
        const command = row.children[1].value.trim();
        if (key && command) {
            binds[key] = command;
        }
    }
    return binds;
}

async function loadProfileNames(selectedName = "") {
    const profiles = await api("/api/profiles");
    profileSelect.replaceChildren();
    const names = Object.keys(profiles);

    if (names.length === 0) {
        const option = document.createElement("option");
        option.textContent = "Профилей пока нет";
        option.value = "";
        profileSelect.append(option);
        activeName = "";
        editor.hidden = true;
        return;
    }

    for (const name of names) {
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        profileSelect.append(option);
    }
    profileSelect.value = names.includes(selectedName) ? selectedName : names[0];
    await openProfile(profileSelect.value);
}

async function openProfile(name) {
    if (!name) return;
    const profile = await api("/api/profiles/" + encodeURIComponent(name));
    activeName = name;
    document.querySelector("#profile-title").textContent = "Профиль: " + name;
    sensitivityInput.value = profile.sensitivity;
    bindsBox.replaceChildren();
    for (const [key, command] of Object.entries(profile.binds || {})) {
        addBindRow(key, command);
    }
    extrasInput.value = (profile.extras || []).join("\n");
    editor.hidden = false;
}

async function createProfile() {
    const name = prompt("Имя профиля (латинские буквы, цифры, _ или -):");
    if (!name) return;
    await api("/api/profiles", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({name: name.trim(), sensitivity: 2, binds: {}, extras: []})
    });
    await loadProfileNames(name.trim());
    showMessage("Профиль создан.");
}

async function saveProfile() {
    const sensitivity = Number(sensitivityInput.value);
    const extras = extrasInput.value.split("\n").map(line => line.trim()).filter(Boolean);
    await api("/api/profiles/" + encodeURIComponent(activeName), {
        method: "PUT",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({sensitivity, binds: readBinds(), extras})
    });
    showMessage("Изменения сохранены.");
}

profileSelect.addEventListener("change", async () => {
    try {
        await openProfile(profileSelect.value);
        showMessage("");
    } catch (error) {
        showMessage(error.message, true);
    }
});

document.querySelector("#new-profile").addEventListener("click", async () => {
    try {
        await createProfile();
    } catch (error) {
        showMessage(error.message, true);
    }
});

document.querySelector("#add-bind").addEventListener("click", () => addBindRow());

document.querySelector("#save-profile").addEventListener("click", async () => {
    try {
        await saveProfile();
    } catch (error) {
        showMessage(error.message, true);
    }
});

document.querySelector("#download-cfg").addEventListener("click", () => {
    if (activeName) {
        window.location.href = "/api/profiles/" + encodeURIComponent(activeName) + "/cfg";
    }
});

document.querySelector("#delete-profile").addEventListener("click", async () => {
    if (!activeName || !confirm("Удалить профиль " + activeName + "?")) return;
    try {
        await api("/api/profiles/" + encodeURIComponent(activeName), {method: "DELETE"});
        await loadProfileNames();
        showMessage("Профиль удалён.");
    } catch (error) {
        showMessage(error.message, true);
    }
});

loadProfileNames().catch(error => showMessage(error.message, true));
