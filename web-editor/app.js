const translations = {
  es: {
    document_title: "Editor de feeds por país", brand_label: "Editor de catálogos", local_editing: "Edición local", save_changes: "Guardar cambios",
    source_admin: "ADMINISTRACIÓN DE FUENTES", catalog_title: "Catálogo por país", catalog_subtitle: "Edita un feed y mantén OPML y JSON sincronizados.",
    country: "País", select_country: "Seleccionar país", search_country: "Buscar país o código…", search_country_aria: "Buscar país por nombre o código", no_country_matches: "No hay países coincidentes.", feeds: "Feeds", add: "＋ Agregar", search_feed: "Buscar feed…", feeds_country: "Feeds del país",
    reorder_hint: "Usa ↑ ↓ para cambiar el orden. El orden se guarda en ambos archivos.", feed_record: "FICHA DEL FEED", select_feed: "Selecciona un feed", new_feed: "Nuevo feed",
    visible_name: "Nombre visible", visible_name_example: "Ej. Noticias del país", feed_url: "URL del feed", opml_text: "Texto OPML", outline_name: "Nombre del outline",
    description: "Descripción", feed_summary: "Resumen del feed", website: "Sitio web", category: "Categoría", category_example: "Noticias, tecnología…",
    required_config: "CONFIGURACIÓN OBLIGATORIA", json_details: "Datos complementarios JSON", json_helper: "Al agregar desde OPML, completa esta configuración para crear también su ficha JSON.",
    json_object_help: 'Objeto JSON, ej. { "title": ["item/title"] }', nodes_help: "Lista de nodos XML observados.", languages_help: 'Lista, ej. [{"code":"es","name":"Spanish"}]',
    remove_feed: "Eliminar feed", apply_catalog: "Aplicar al catálogo", preview: "VISTA PREVIA", feed_content: "Contenido del feed", preview_code: "Código", preview_site: "Sitio web", preview_loading: "Cargando contenido del feed…", preview_failed: "No se pudo cargar el contenido del feed.", open_feed: "Abrir feed ↗",
    choose_feed_preview: "Elige un feed para previsualizarlo", iframe_note: "El contenido del feed se mostrará aquí como código.",
    iframe_title: "Vista previa del feed seleccionado", saved_files: "Los cambios se escriben en", switch_to_english: "Cambiar idioma a inglés", switch_to_spanish: "Cambiar idioma a español",
  },
  en: {
    document_title: "Country feed editor", brand_label: "Catalog editor", local_editing: "Local editing", save_changes: "Save changes",
    source_admin: "FEED MANAGEMENT", catalog_title: "Country catalog", catalog_subtitle: "Edit a feed and keep OPML and JSON in sync.",
    country: "Country", select_country: "Select country", search_country: "Search country or code…", search_country_aria: "Search countries by name or code", no_country_matches: "No matching countries.", feeds: "Feeds", add: "＋ Add", search_feed: "Search feeds…", feeds_country: "Country feeds",
    reorder_hint: "Use ↑ ↓ to reorder. The order is saved to both files.", feed_record: "FEED DETAILS", select_feed: "Select a feed", new_feed: "New feed",
    visible_name: "Display name", visible_name_example: "E.g. Country news", feed_url: "Feed URL", opml_text: "OPML text", outline_name: "Outline name",
    description: "Description", feed_summary: "Feed summary", website: "Website", category: "Category", category_example: "News, technology…",
    required_config: "REQUIRED CONFIGURATION", json_details: "Additional JSON data", json_helper: "When adding from OPML, complete this configuration to also create its JSON record.",
    json_object_help: 'JSON object, e.g. { "title": ["item/title"] }', nodes_help: "List of observed XML nodes.", languages_help: 'List, e.g. [{"code":"en","name":"English"}]',
    remove_feed: "Remove feed", apply_catalog: "Apply to catalog", preview: "PREVIEW", feed_content: "Feed content", preview_code: "Code", preview_site: "Website", preview_loading: "Loading feed content…", preview_failed: "Could not load feed content.", open_feed: "Open feed ↗",
    choose_feed_preview: "Choose a feed to preview", iframe_note: "Feed content appears here as formatted code.",
    iframe_title: "Preview of selected feed", saved_files: "Changes are written to", switch_to_english: "Switch language to English", switch_to_spanish: "Cambiar idioma a español",
  },
};
const state = { countries: [], country: null, countryName: "", feeds: [], selected: null, adding: false, changed: false, formDirty: false,
  language: localStorage.getItem("feed-editor-language") === "en" ? "en" : "es", statusText: "" };
const $ = (selector) => document.querySelector(selector);
const form = $("#feed-form");
const countrySelect = $("#country-select");
const statusBox = $("#status");
let previewUrl = "";
let previewRequestId = 0;

function tx(key) { return translations[state.language][key] || translations.es[key] || key; }

function translatedFeedback(text) {
  if (state.language === "es" || !text) return text;
  const exact = {
    "Cargando país…": "Loading country…", "No se pudo guardar.": "Could not save changes.", "Error al cargar.": "Could not load country.",
    "No se pudo identificar el código del país.": "Could not identify the country code.",
    "Este país aún no tiene feeds.": "This country has no feeds yet.", "Sin coincidencias.": "No matches.",
    "Completa los campos requeridos, incluida la configuración JSON.": "Complete all required fields, including the JSON configuration.",
    "Este feed ya existe en el país.": "This feed already exists in this country.",
    "Para agregar, define al menos un article_field y un article_node en JSON.": "To add a feed, define at least one article_field and one article_node in JSON.",
    "Ficha aplicada en memoria. Guarda para escribir OPML y JSON.": "Record applied in memory. Save to write OPML and JSON.",
    "Orden actualizado. Guarda para sincronizar ambos archivos.": "Order updated. Save to synchronize both files.",
    "Guardando OPML y JSON…": "Saving OPML and JSON…", "Cambios guardados en OPML y JSON.": "Changes saved to OPML and JSON.", "Guardado ✓": "Saved ✓",
    "Feed eliminado en memoria. Guarda para actualizar ambos archivos.": "Feed removed in memory. Save to update both files.",
    "No se pudo iniciar el editor:": "Could not start the editor:",
  };
  if (exact[text]) return exact[text];
  const loaded = text.match(/^(.+) · (\d+) feeds cargados\.$/);
  if (loaded) return `${loaded[1]} · ${loaded[2]} feeds loaded.`;
  const count = text.match(/^(\d+) (registro|registros)$/);
  if (count) return `${count[1]} ${Number(count[1]) === 1 ? "record" : "records"}`;
  if (/^article_(fields|nodes|languages) debe ser JSON válido\.$/.test(text)) return text.replace("debe ser JSON válido.", "must be valid JSON.");
  if (/^article_fields debe ser un objeto JSON\.$/.test(text)) return "article_fields must be a JSON object.";
  if (/^(article_nodes|languages) debe ser una lista JSON\.$/.test(text)) return text.replace("debe ser una lista JSON.", "must be a JSON array.");
  if (text.startsWith("Registro ") && text.includes("completa configuración JSON")) return text.replace("completa configuración JSON (article_fields, article_nodes y languages).", "must include JSON configuration (article_fields, article_nodes, and languages).");
  if (text.startsWith("Registro ") && text.includes("URL del feed debe usar")) return text.replace("URL del feed debe usar http o https.", "feed URL must use http or https.");
  if (text.startsWith("Registro ") && text.includes("es obligatorio.")) return text.replace("es obligatorio.", "is required.");
  if (text.startsWith("No se pudo iniciar el editor:")) return text.replace("No se pudo iniciar el editor:", "Could not start the editor:");
  if (text === "Hay cambios sin guardar. Descartarlos y cambiar de país?") return "There are unsaved changes. Discard them and switch countries?";
  if (text === "Descartar los cambios sin aplicar de esta ficha?") return "Discard unapplied changes to this record?";
  if (text.startsWith("Eliminar “") && text.endsWith("” de OPML y JSON?")) return text.replace("Eliminar “", "Remove “").replace(" de OPML y JSON?", " from OPML and JSON?");
  return text;
}

function message(text = "", error = false) {
  state.statusText = text;
  statusBox.textContent = translatedFeedback(text);
  statusBox.classList.toggle("error", error);
}

function applyLanguage() {
  document.documentElement.lang = state.language;
  document.title = tx("document_title");
  document.querySelectorAll("[data-i18n]").forEach((element) => { element.textContent = tx(element.dataset.i18n); });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((element) => { element.placeholder = tx(element.dataset.i18nPlaceholder); });
  document.querySelectorAll("[data-i18n-aria]").forEach((element) => { element.setAttribute("aria-label", tx(element.dataset.i18nAria)); });
  document.querySelectorAll("[data-i18n-title]").forEach((element) => { element.title = tx(element.dataset.i18nTitle); });
  const languageButton = $("#language-button");
  languageButton.textContent = state.language === "es" ? "EN" : "ES";
  languageButton.title = state.language === "es" ? tx("switch_to_english") : tx("switch_to_spanish");
  languageButton.setAttribute("aria-label", languageButton.title);
  $("#save-button").textContent = state.changed ? `${tx("save_changes")} ·` : tx("save_changes");
  $("#feed-count").textContent = formatCount(state.feeds.length);
  if (!state.selected && !state.adding) $("#form-heading").textContent = tx("select_feed");
  else if (state.adding) $("#form-heading").textContent = tx("new_feed");
  if (state.adding) $("#editing-badge").textContent = state.language === "es" ? "NUEVO · OPML + JSON" : "NEW · OPML + JSON";
  statusBox.textContent = translatedFeedback(state.statusText);
  renderCountryOptions();
  renderList();
}

function formatCount(count) {
  if (state.language === "en") return `${count} ${count === 1 ? "record" : "records"}`;
  return `${count} ${count === 1 ? "registro" : "registros"}`;
}

function ask(text) { return confirm(translatedFeedback(text)); }

function setChanged() {
  state.changed = true;
  $("#save-button").textContent = "Guardar cambios ·";
}

function selectedFeed() {
  return state.feeds.find((feed) => feed.id === state.selected) || null;
}

function displayName(feed) {
  try { return new URL(feed.feed_url).hostname.replace(/^www\./, ""); } catch { return feed.feed_url; }
}

function renderCountryOptions() {
  const query = $("#country-search").value.trim().normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase();
  const matches = state.countries.filter(({ code, name }) =>
    `${name} ${code}`.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase().includes(query));
  if (!countrySelect.options.length) countrySelect.replaceChildren(...state.countries.map(({ code, name }) => {
    const option = document.createElement("option");
    option.value = code;
    option.textContent = `${name} - ${code}`;
    return option;
  }));
  const selectedCode = countrySelect.value || state.country;
  const selected = state.countries.find(({ code }) => code === selectedCode);
  $("#country-value").textContent = selected ? `${selected.name} - ${selected.code}` : tx("select_country");
  const optionList = $("#country-options");
  optionList.replaceChildren(...matches.map(({ code, name }) => {
    const option = document.createElement("button");
    option.type = "button";
    option.className = "country-option";
    option.setAttribute("role", "option");
    option.setAttribute("aria-selected", String(code === selectedCode));
    option.textContent = `${name} - ${code}`;
    option.addEventListener("click", () => {
      countrySelect.value = code;
      $("#country-menu").hidden = true;
      $("#country-trigger").setAttribute("aria-expanded", "false");
      countrySelect.dispatchEvent(new Event("change", { bubbles: true }));
    });
    return option;
  }));
  if (!matches.length) {
    const empty = document.createElement("p");
    empty.className = "country-empty";
    empty.textContent = tx("no_country_matches");
    optionList.append(empty);
  }
}

function renderList() {
  const filter = $("#search-input").value.trim().toLocaleLowerCase();
  const list = $("#feed-list");
  list.replaceChildren();
  const visible = state.feeds.map((feed, index) => ({ feed, index })).filter(({ feed }) =>
    `${feed.title} ${feed.feed_url}`.toLocaleLowerCase().includes(filter));
  $("#feed-count").textContent = formatCount(state.feeds.length);
  if (!visible.length) {
    const empty = document.createElement("li"); empty.className = "empty-row";
    empty.textContent = translatedFeedback(state.feeds.length ? "Sin coincidencias." : "Este país aún no tiene feeds.");
    list.append(empty); return;
  }
  for (const { feed, index } of visible) {
    const row = document.createElement("li"); row.className = `feed-row${feed.id === state.selected ? " selected" : ""}`;
    const pick = document.createElement("button"); pick.className = "feed-select"; pick.type = "button";
    pick.innerHTML = `<span class="feed-index">${String(index + 1).padStart(2, "0")}</span><span class="feed-copy"><span class="feed-name"></span><span class="feed-domain"></span></span>`;
    pick.querySelector(".feed-name").textContent = feed.title;
    pick.querySelector(".feed-domain").textContent = displayName(feed);
    pick.addEventListener("click", () => selectFeed(feed.id));
    const actions = document.createElement("span"); actions.className = "reorder";
    for (const [label, delta] of [["↑", -1], ["↓", 1]]) {
      const button = document.createElement("button"); button.type = "button"; button.textContent = label;
      button.title = state.language === "es" ? (delta < 0 ? "Mover arriba" : "Mover abajo") : (delta < 0 ? "Move up" : "Move down");
      button.setAttribute("aria-label", `${button.title}: ${feed.title}`);
      button.disabled = index + delta < 0 || index + delta >= state.feeds.length;
      button.addEventListener("click", () => moveFeed(index, delta)); actions.append(button);
    }
    row.append(pick, actions); list.append(row);
  }
}

function setPreview(url) {
  const frame = $("#feed-frame"), empty = $("#preview-empty"), link = $("#open-feed");
  const code = $("#feed-code"), output = $("#feed-code-content");
  previewUrl = url || "";
  const requestId = ++previewRequestId;
  frame.classList.remove("visible");
  code.hidden = !url;
  empty.classList.toggle("hidden", Boolean(url));
  $("#preview-code-button").classList.add("active");
  $("#preview-code-button").setAttribute("aria-pressed", "true");
  $("#preview-site-button").classList.remove("active");
  $("#preview-site-button").setAttribute("aria-pressed", "false");
  if (!url) { frame.removeAttribute("src"); output.textContent = ""; link.removeAttribute("href"); return; }
  frame.removeAttribute("src");
  output.textContent = tx("preview_loading");
  link.href = url;
  fetch(`/api/feed-preview?url=${encodeURIComponent(url)}`)
    .then(async (response) => {
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || tx("preview_failed"));
      return data.content;
    })
    .then((content) => { if (requestId === previewRequestId) output.textContent = content; })
    .catch(() => { if (requestId === previewRequestId) output.textContent = tx("preview_failed"); });
}

function setPreviewMode(mode) {
  if (!previewUrl) return;
  const showCode = mode === "code";
  const frame = $("#feed-frame");
  $("#feed-code").hidden = !showCode;
  frame.classList.toggle("visible", !showCode);
  if (!showCode && frame.src !== previewUrl) frame.src = previewUrl;
  $("#preview-code-button").classList.toggle("active", showCode);
  $("#preview-code-button").setAttribute("aria-pressed", String(showCode));
  $("#preview-site-button").classList.toggle("active", !showCode);
  $("#preview-site-button").setAttribute("aria-pressed", String(!showCode));
}

function fillForm(feed) {
  form.elements.title.value = feed?.title || "";
  form.elements.feed_url.value = feed?.feed_url || "";
  form.elements.text.value = feed?.text || "";
  form.elements.description.value = feed?.description || "";
  form.elements.website_url.value = feed?.website_url || "";
  form.elements.category.value = feed?.category || "";
  form.elements.article_fields.value = JSON.stringify(feed?.article_fields ?? {}, null, 2);
  form.elements.article_nodes.value = JSON.stringify(feed?.article_nodes ?? [], null, 2);
  form.elements.languages.value = JSON.stringify(feed?.languages ?? [], null, 2);
  state.formDirty = false;
}

function selectFeed(id) {
  if (state.formDirty && !ask("Descartar los cambios sin aplicar de esta ficha?")) return;
  state.selected = id; state.adding = false;
  const feed = selectedFeed();
  $("#form-heading").textContent = feed?.title || tx("select_feed");
  $("#editing-badge").textContent = "OPML + JSON";
  $("#remove-button").style.visibility = feed ? "visible" : "hidden";
  fillForm(feed); setPreview(feed?.feed_url); renderList(); message();
}

function startNew() {
  if (state.formDirty && !ask("Descartar los cambios sin aplicar de esta ficha?")) return;
  state.selected = null; state.adding = true; fillForm(null);
  $("#form-heading").textContent = tx("new_feed"); $("#editing-badge").textContent = state.language === "es" ? "NUEVO · OPML + JSON" : "NEW · OPML + JSON";
  $("#remove-button").style.visibility = "hidden"; setPreview(""); renderList();
  form.elements.title.focus(); message("Completa los campos requeridos, incluida la configuración JSON.");
}

function parseJsonField(name, expectedType) {
  let value;
  try { value = JSON.parse(form.elements[name].value); } catch { throw new Error(`${name} debe ser JSON válido.`); }
  if (expectedType === "object" && (!value || Array.isArray(value) || typeof value !== "object")) throw new Error(`${name} debe ser un objeto JSON.`);
  if (expectedType === "array" && !Array.isArray(value)) throw new Error(`${name} debe ser una lista JSON.`);
  return value;
}

function commitForm() {
  if (!form.reportValidity()) return false;
  let fields, nodes, languages;
  try {
    fields = parseJsonField("article_fields", "object");
    nodes = parseJsonField("article_nodes", "array");
    languages = parseJsonField("languages", "array");
  } catch (error) { message(error.message, true); return false; }
  if (state.adding && (Object.keys(fields).length === 0 || nodes.length === 0)) {
    message("Para agregar, define al menos un article_field y un article_node en JSON.", true); return false;
  }
  const feed = {
    id: state.adding ? form.elements.feed_url.value.trim() : selectedFeed()?.id,
    feed_url: form.elements.feed_url.value.trim(), title: form.elements.title.value.trim(),
    text: form.elements.text.value.trim(), description: form.elements.description.value.trim(),
    website_url: form.elements.website_url.value.trim(), category: form.elements.category.value.trim(),
    type: "rss", article_fields: fields, article_nodes: nodes, languages,
  };
  if (state.adding) {
    if (state.feeds.some((item) => item.feed_url === feed.feed_url)) { message("Este feed ya existe en el país.", true); return false; }
    state.feeds.push(feed); state.selected = feed.id; state.adding = false;
  } else {
    const previous = selectedFeed();
    if (state.feeds.some((item) => item.id !== previous.id && item.feed_url === feed.feed_url)) { message("Este feed ya existe en el país.", true); return false; }
    Object.assign(previous, feed);
    // Keep stable UI identity when user edits URL.
    previous.id = feed.id || previous.feed_url;
    state.selected = previous.id;
  }
  state.formDirty = false; setChanged(); $("#form-heading").textContent = feed.title;
  $("#editing-badge").textContent = "OPML + JSON"; setPreview(feed.feed_url); renderList();
  message("Ficha aplicada en memoria. Guarda para escribir OPML y JSON."); return true;
}

function moveFeed(index, delta) {
  if (state.formDirty && !commitForm()) return;
  const destination = index + delta;
  if (destination < 0 || destination >= state.feeds.length) return;
  [state.feeds[index], state.feeds[destination]] = [state.feeds[destination], state.feeds[index]];
  setChanged(); renderList(); message("Orden actualizado. Guarda para sincronizar ambos archivos.");
}

async function save() {
  if (state.formDirty && !commitForm()) return;
  if (!state.country) return;
  const button = $("#save-button"); button.disabled = true; message("Guardando OPML y JSON…");
  try {
    const response = await fetch("/api/country", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ country: { code: state.country }, feeds: state.feeds }) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "No se pudo guardar.");
    state.changed = false; button.textContent = translatedFeedback("Guardado ✓"); message("Cambios guardados en OPML y JSON.");
  } catch (error) { message(error.message, true); }
  finally { button.disabled = false; }
}

async function loadCountry(code) {
  if (code && typeof code === "object") code = code.code;
  if (typeof code !== "string" || !code) { message("No se pudo identificar el código del país.", true); return; }
  if ((state.changed || state.formDirty) && !ask("Hay cambios sin guardar. Descartarlos y cambiar de país?")) {
    countrySelect.value = state.country; renderCountryOptions(); return;
  }
  message("Cargando país…");
  try {
    const response = await fetch(`/api/country?code=${encodeURIComponent(code)}`);
    const data = await response.json(); if (!response.ok) throw new Error(data.error || "Error al cargar.");
    state.country = code; state.countryName = data.country.name; countrySelect.value = code; renderCountryOptions();
    localStorage.setItem("feed-editor-country", code);
    state.feeds = data.feeds; state.selected = data.feeds[0]?.id || null;
    state.changed = false; state.formDirty = false; state.adding = false; $("#save-button").textContent = tx("save_changes");
    if (state.selected) selectFeed(state.selected); else { fillForm(null); setPreview(""); renderList(); }
    message(`${state.countryName} · ${state.feeds.length} feeds cargados.`);
  } catch (error) { message(error.message, true); }
}

async function init() {
  try {
    const response = await fetch("/api/countries"); const data = await response.json();
    state.countries = data.countries.map((country) => typeof country === "string"
      ? { code: country, name: country } : country);
    renderCountryOptions();
    const countryMenu = $("#country-menu");
    const countryTrigger = $("#country-trigger");
    countryTrigger.addEventListener("click", () => {
      countryMenu.hidden = !countryMenu.hidden;
      countryTrigger.setAttribute("aria-expanded", String(!countryMenu.hidden));
      if (!countryMenu.hidden) { $("#country-search").focus(); renderCountryOptions(); }
    });
    $("#country-search").addEventListener("input", renderCountryOptions);
    $("#country-search").addEventListener("keydown", (event) => {
      if (event.key === "Escape") { countryMenu.hidden = true; countryTrigger.setAttribute("aria-expanded", "false"); countryTrigger.focus(); }
    });
    document.addEventListener("click", (event) => {
      if (!event.target.closest(".country-controls")) { countryMenu.hidden = true; countryTrigger.setAttribute("aria-expanded", "false"); }
    });
    countrySelect.addEventListener("change", () => {
      $("#country-search").value = "";
      renderCountryOptions();
      loadCountry(countrySelect.value);
    });
    $("#search-input").addEventListener("input", renderList);
    $("#preview-code-button").addEventListener("click", () => setPreviewMode("code"));
    $("#preview-site-button").addEventListener("click", () => setPreviewMode("site"));
    $("#language-button").addEventListener("click", () => {
      state.language = state.language === "es" ? "en" : "es";
      localStorage.setItem("feed-editor-language", state.language);
      applyLanguage();
    });
    $("#new-button").addEventListener("click", startNew);
    $("#save-button").addEventListener("click", save);
    $("#apply-button").addEventListener("click", (event) => { event.preventDefault(); commitForm(); });
    form.addEventListener("submit", (event) => { event.preventDefault(); commitForm(); });
    form.addEventListener("input", () => { state.formDirty = true; });
    $("#remove-button").addEventListener("click", () => {
      const feed = selectedFeed(); if (!feed || !ask(`Eliminar “${feed.title}” de OPML y JSON?`)) return;
      state.feeds = state.feeds.filter((item) => item.id !== feed.id); setChanged();
      state.selected = state.feeds[0]?.id || null;
      if (state.selected) selectFeed(state.selected); else { fillForm(null); setPreview(""); renderList(); }
      message("Feed eliminado en memoria. Guarda para actualizar ambos archivos.");
    });
    window.addEventListener("beforeunload", (event) => { if (state.changed || state.formDirty) { event.preventDefault(); event.returnValue = ""; } });
    applyLanguage();
    const remembered = localStorage.getItem("feed-editor-country");
    const initial = state.countries.some(({ code }) => code === remembered) ? remembered
      : state.countries.some(({ code }) => code === "MEX") ? "MEX" : state.countries[0]?.code;
    await loadCountry(initial);
  } catch (error) { message(`No se pudo iniciar el editor: ${error.message}`, true); }
}

init();
