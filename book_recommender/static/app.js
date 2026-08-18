const state = { view: "search", seed: null };

const elements = {
  status: document.querySelector("#status"),
  message: document.querySelector("#message"),
  results: document.querySelector("#results"),
  resultsSection: document.querySelector("#results-section"),
  resultsTitle: document.querySelector("#results-title"),
  resultCount: document.querySelector("#result-count"),
  seed: document.querySelector("#seed"),
  query: document.querySelector("#query"),
};

async function request(path) {
  const response = await fetch(path);
  if (!response.ok) {
    let message = `請求失敗（${response.status}）`;
    try {
      const payload = await response.json();
      message = payload.detail || message;
    } catch (_) {
      // Keep the generic error when the response is not JSON.
    }
    throw new Error(message);
  }
  return response.json();
}

function setMessage(message = "", isError = false) {
  elements.message.textContent = message;
  elements.message.classList.toggle("error", isError);
}

function escapeHtml(value = "") {
  const node = document.createElement("span");
  node.textContent = value;
  return node.innerHTML;
}

function bookMeta(book) {
  return [book.author, book.year, book.isbn ? `ISBN ${book.isbn}` : ""]
    .filter(Boolean)
    .map(escapeHtml)
    .join(" · ");
}

function renderSeed(book) {
  state.seed = book;
  elements.seed.innerHTML = `
    <article class="seed-card">
      <div class="book-mark" aria-hidden="true">書</div>
      <div>
        <p class="eyebrow">REFERENCE BOOK</p>
        <h3>${escapeHtml(book.title)}</h3>
        <p class="meta">${bookMeta(book)}</p>
        ${book.subjects ? `<p class="meta">${escapeHtml(book.subjects)}</p>` : ""}
      </div>
    </article>`;
}

function renderResults(books, title) {
  elements.resultsTitle.textContent = title;
  elements.resultCount.textContent = `${books.length} 本`;
  elements.results.innerHTML = "";
  books.forEach((book) => {
    const card = document.createElement("article");
    card.className = "card";
    card.innerHTML = `
      <span class="tag">${escapeHtml(book.subjects || "推薦書目")}</span>
      <h3>${escapeHtml(book.title)}</h3>
      <p class="meta">${bookMeta(book)}</p>
      ${book.description ? `<p class="description">${escapeHtml(book.description)}</p>` : ""}
      <button type="button">以這本書繼續探索</button>`;
    card.querySelector("button").addEventListener("click", () => explore(book));
    elements.results.appendChild(card);
  });
  elements.resultsSection.classList.toggle("hidden", books.length === 0);
}

async function search(query) {
  setMessage("正在建立查詢向量並搜尋…");
  elements.resultsSection.classList.add("hidden");
  try {
    const payload = await request(`/api/search?q=${encodeURIComponent(query)}&limit=12`);
    renderResults(payload.results, `「${query}」的搜尋結果`);
    setMessage("");
  } catch (error) {
    setMessage(error.message, true);
  }
}

async function explore(book) {
  switchView("explore");
  renderSeed(book);
  setMessage("正在尋找相似書籍…");
  try {
    const payload = await request(
      `/api/books/${encodeURIComponent(book.custom_id)}/recommendations?limit=12`,
    );
    renderSeed(payload.seed);
    renderResults(payload.results, "相似書籍推薦");
    setMessage("");
  } catch (error) {
    setMessage(error.message, true);
  }
}

async function randomBook() {
  setMessage("正在挑選一本書…");
  try {
    const payload = await request("/api/books/random?limit=1");
    if (payload.results.length) await explore(payload.results[0]);
  } catch (error) {
    setMessage(error.message, true);
  }
}

function switchView(view) {
  state.view = view;
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.view === view);
  });
  document.querySelector("#search-view").classList.toggle("hidden", view !== "search");
  document.querySelector("#explore-view").classList.toggle("hidden", view !== "explore");
  if (view === "explore" && !state.seed) randomBook();
}

document.querySelector("#search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const query = elements.query.value.trim();
  if (query) search(query);
});

document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    elements.query.value = button.dataset.example;
    search(button.dataset.example);
  });
});

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => switchView(tab.dataset.view));
});

document.querySelector("#random-button").addEventListener("click", randomBook);

request("/api/health")
  .then((health) => {
    elements.status.textContent = health.ready
      ? `已載入 ${health.table_count.toLocaleString()} 筆書目`
      : "尚未匯入書目";
    elements.status.classList.add(health.ready ? "ready" : "error");
    if (!health.ready) setMessage(health.detail, true);
  })
  .catch((error) => {
    elements.status.textContent = "無法連線";
    elements.status.classList.add("error");
    setMessage(error.message, true);
  });

