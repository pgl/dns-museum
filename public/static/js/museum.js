const featuredPool = document.querySelector("[data-featured-pool]");
if (featuredPool?.content) {
  const grid = document.querySelector(".home-featured-grid");
  const count = grid.children.length;
  const cards = [...grid.children, ...featuredPool.content.children];
  // Consecutive UTC days take consecutive cards from one circular list.
  const day = Math.floor(Date.now() / 86_400_000);
  const start = (day * count % cards.length + cards.length) % cards.length;
  if (start) {
    const featured = Array.from({ length: count }, (_, index) => cards[(start + index) % cards.length]);
    grid.replaceChildren(...featured);
  }
}

if (navigator.clipboard?.writeText) {
  document.querySelectorAll("code[data-copy-command]").forEach((code) => {
    const button = document.createElement("button");
    button.className = "command-copy";
    button.type = "button";
    button.textContent = "Copy";
    button.setAttribute("aria-live", "polite");
    button.title = "Copy command";

    const block = code.closest("pre");
    if (block) {
      const wrapper = document.createElement("div");
      wrapper.className = "command-block";
      block.before(wrapper);
      wrapper.append(block, button);
    } else {
      code.after(button);
    }

    let reset;
    button.addEventListener("click", async () => {
      clearTimeout(reset);
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = "Copied";
      } catch {
        window.getSelection()?.selectAllChildren(code);
        button.textContent = "Blocked";
      }
      reset = setTimeout(() => { button.textContent = "Copy"; }, 2500);
    });
  });
}

const normalize = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase();

const quickSearch = document.querySelector("[data-quick-search]");
if (quickSearch) {
  const input = quickSearch.querySelector("input");
  const list = quickSearch.querySelector(".quick-search-results");
  const status = quickSearch.querySelector("[role=status]");
  let results = null;
  let loading = false;
  let matches = [];
  let matchIndex = -1;

  const select = (index, scroll = false) => {
    matches.forEach(({ link }, i) => link.setAttribute("aria-selected", String(i === index)));
    matchIndex = index;
    const selected = matches[index];
    if (selected) {
      input.setAttribute("aria-activedescendant", selected.link.id);
      if (scroll) selected.link.scrollIntoView({ block: "nearest" });
    } else {
      input.removeAttribute("aria-activedescendant");
    }
  };

  const update = () => {
    if (!results) return;
    const query = normalize(input.value.trim()).replace(/\s+/g, " ");
    const terms = query.split(/\s+/).filter(Boolean);
    matches = results.filter(({ item, link, text }) => {
      item.hidden = !terms.every((term) => text.includes(term));
      link.setAttribute("aria-selected", "false");
      return !item.hidden;
    });
    const rank = ({ normalizedTitle }) => normalizedTitle === query ? 0 : normalizedTitle.startsWith(query) ? 1 : normalizedTitle.includes(query) ? 2 : terms.every((term) => normalizedTitle.includes(term)) ? 3 : 4;
    if (query) matches.sort((a, b) => rank(a) - rank(b));
    matches.forEach(({ item }) => list.append(item));
    list.scrollTop = 0;
    select(matches.length ? 0 : -1);
    input.setAttribute("aria-expanded", String(matches.length > 0));
    status.textContent = `${matches.length} ${matches.length === 1 ? "result" : "results"}`;
  };

  const load = async () => {
    if (results || loading) return;
    loading = true;
    status.textContent = "Loading search results…";
    try {
      const response = await fetch("/museum-search.json");
      if (!response.ok) throw new Error("Could not load the search index.");
      const entries = await response.json();
      const fragment = document.createDocumentFragment();
      const loadedResults = entries.map(({ url, title, summary, text }, index) => {
        const item = document.createElement("li");
        const link = document.createElement("a");
        const heading = document.createElement("strong");
        const description = document.createElement("span");
        link.href = url;
        link.id = `quick-search-result-${index}`;
        link.setAttribute("role", "option");
        link.setAttribute("aria-selected", "false");
        link.tabIndex = -1;
        item.setAttribute("role", "presentation");
        heading.textContent = title;
        description.textContent = summary;
        link.append(heading, description);
        item.append(link);
        fragment.append(item);
        return { item, link, normalizedTitle: normalize(title), text: normalize(`${title} ${summary} ${text}`) };
      });
      list.append(fragment);
      results = loadedResults;
      update();
    } catch {
      status.textContent = "Search is temporarily unavailable.";
    } finally {
      loading = false;
    }
  };

  const open = () => {
    if (!quickSearch.open) {
      update();
      quickSearch.showModal();
    }
    input.focus();
    load();
  };

  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && !event.altKey && event.key.toLowerCase() === "k") {
      if (event.target.closest("[contenteditable=true]")) return;
      event.preventDefault();
      open();
      input.select();
    }
  });
  document.querySelector("[data-search-open]").addEventListener("click", open);
  quickSearch.querySelector("[data-search-close]").addEventListener("click", () => quickSearch.close());
  quickSearch.addEventListener("click", (event) => { if (event.target === quickSearch) quickSearch.close(); });
  input.addEventListener("input", update);
  input.addEventListener("keydown", (event) => {
    if (event.isComposing || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    if (event.key === "Enter" && matches[matchIndex]) {
      event.preventDefault();
      matches[matchIndex].link.click();
      return;
    }
    if (!["Tab", "ArrowDown", "ArrowUp"].includes(event.key) || !matches.length) return;
    if (event.key === "Tab" && matches.length === 1) return;
    event.preventDefault();
    const direction = event.key === "ArrowUp" ? -1 : 1;
    select((matchIndex + direction + matches.length) % matches.length, true);
  });
}
