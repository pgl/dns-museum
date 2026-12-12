const searchInput = document.querySelector("[data-collection-search]");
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
  let navigated = false;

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
    navigated = false;
    select(matches.length ? 0 : -1);
    input.setAttribute("aria-expanded", String(matches.length > 0));
    status.textContent = `${matches.length} ${matches.length === 1 ? "exhibit" : "exhibits"}`;
  };

  const load = async () => {
    if (results || loading) return;
    loading = true;
    status.textContent = "Loading exhibits…";
    try {
      const response = await fetch("/search-index.json");
      if (!response.ok) throw new Error("Could not load the exhibit index.");
      const entries = await response.json();
      const fragment = document.createDocumentFragment();
      const loadedResults = entries.map(({ slug, title, summary, text }, index) => {
        const item = document.createElement("li");
        const link = document.createElement("a");
        const heading = document.createElement("strong");
        const description = document.createElement("span");
        link.href = `/exhibits/${encodeURIComponent(slug)}`;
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
    if (event.key === "Tab" && (!input.value.trim() || (matches.length === 1 && navigated))) return;
    event.preventDefault();
    if (event.key !== "Tab" || navigated) {
      const direction = event.key === "ArrowUp" ? -1 : 1;
      select((matchIndex + direction + matches.length) % matches.length, true);
    } else {
      select(matchIndex, true);
    }
    navigated = true;
  });
}

if (searchInput) {
  const cards = Array.from(document.querySelectorAll("[data-exhibit-card]"), (card) => ({
    card,
    text: normalize(card.dataset.searchText),
  }));
  const status = document.querySelector("#search-status");
  const emptyMessage = document.querySelector("[data-no-search-results]");

  searchInput.addEventListener("input", () => {
    const query = normalize(searchInput.value.trim());
    let visibleCount = 0;

    cards.forEach(({ card, text }) => {
      const matches = text.includes(query);
      card.hidden = !matches;
      if (matches) visibleCount += 1;
    });

    document.querySelectorAll(".collection-section").forEach((section) => {
      const sectionCount = section.querySelectorAll("[data-exhibit-card]:not([hidden])").length;
      section.hidden = sectionCount === 0;
      section.querySelector(".collection-section-heading > span").textContent = `${sectionCount} ${sectionCount === 1 ? "entry" : "entries"}`;
      const categoryLink = document.querySelector(`.category-index a[href="#${CSS.escape(section.id)}"]`);
      if (categoryLink) {
        categoryLink.hidden = sectionCount === 0;
        categoryLink.querySelector("small").textContent = sectionCount;
      }
    });

    status.textContent = query
      ? `${visibleCount} ${visibleCount === 1 ? "exhibit" : "exhibits"} found`
      : `${cards.length} exhibits`;
    emptyMessage.hidden = visibleCount !== 0;
  });
}
