(function () {
  var THEME_KEY = "bankq-theme";
  var BW_THEME_KEY = "bw:data-theme";
  var MISTAKES_KEY = "bankq-mistakes";
  var root = document.documentElement;

  function currentTheme() {
    if (root.getAttribute("data-theme") === "dark" || root.classList.contains("dark")) {
      return "dark";
    }
    return "light";
  }

  function readStoredTheme() {
    try {
      var value = localStorage.getItem(THEME_KEY) || localStorage.getItem(BW_THEME_KEY);
      return value === "light" || value === "dark" ? value : null;
    } catch (e) {
      return null;
    }
  }

  function syncThemeButton(theme) {
    var btn = document.querySelector("[data-theme-toggle]");
    if (!btn) return;
    btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    btn.setAttribute(
      "aria-label",
      theme === "dark" ? "当前深色主题，切换为浅色主题" : "当前浅色主题，切换为深色主题"
    );
  }

  function applyTheme(theme, persist) {
    var mode = theme === "dark" ? "dark" : "light";
    root.setAttribute("data-theme", mode);
    root.classList.toggle("dark", mode === "dark");
    root.style.colorScheme = mode;
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", mode === "dark" ? "#0a0a0b" : "#ffffff");
    syncThemeButton(mode);
    if (persist) {
      try {
        localStorage.setItem(THEME_KEY, mode);
        localStorage.setItem(BW_THEME_KEY, mode);
      } catch (e) {}
    }
  }

  function readMistakePrefs() {
    try {
      var raw = localStorage.getItem(MISTAKES_KEY);
      if (!raw) return { added: [], removed: [] };
      var parsed = JSON.parse(raw);
      return {
        added: Array.isArray(parsed.added) ? parsed.added : [],
        removed: Array.isArray(parsed.removed) ? parsed.removed : [],
      };
    } catch (e) {
      return { added: [], removed: [] };
    }
  }

  function isEffectiveMistake(row, prefs) {
    if (prefs.added.indexOf(row.id) !== -1) return true;
    if (prefs.removed.indexOf(row.id) !== -1) return false;
    return !!row.is_mistake;
  }

  function normalize(text) {
    var out = "";
    var chars = Array.from(String(text == null ? "" : text).normalize("NFKC"));
    for (var i = 0; i < chars.length; i++) {
      if (/[\p{L}\p{N}]/u.test(chars[i])) out += chars[i].toLowerCase();
    }
    return out;
  }

  function termsOf(query) {
    var out = [];
    var raw = String(query == null ? "" : query).split(" ");
    for (var i = 0; i < raw.length; i++) {
      var term = normalize(raw[i].trim());
      if (term) out.push(term);
    }
    return out;
  }

  function matchesRow(row, terms, onlyMistakes, prefs) {
    if (onlyMistakes && !isEffectiveMistake(row, prefs)) return false;
    if (!terms.length) return true;
    var optTexts = Array.isArray(row.options)
      ? row.options.map(function (o) {
          return o.text || "";
        })
      : [];
    var keywords = Array.isArray(row.keywords) ? row.keywords.join(" ") : "";
    var hay = normalize([row.question || "", optTexts.join(" "), keywords].join(" "));
    for (var i = 0; i < terms.length; i++) {
      if (hay.indexOf(terms[i]) === -1) return false;
    }
    return true;
  }

  function hasKey(list, key) {
    return Array.isArray(list) && list.indexOf(key) !== -1;
  }

  function markdownFor(rows, prefs) {
    var lines = ["# 银行职员考试题库", ""];
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      var mistake = isEffectiveMistake(row, prefs);
      lines.push(mistake ? "## " + row.id + " [错题]" : "## " + row.id, "", row.question, "");
      var opts = Array.isArray(row.options) ? row.options : [];
      for (var j = 0; j < opts.length; j++) {
        var opt = opts[j];
        var isOk = hasKey(row.correct_keys, opt.key);
        var isWrongPick = !isOk && hasKey(row.user_selected_keys, opt.key);
        if (isOk) {
          lines.push("- **" + opt.key + ". " + opt.text + " ✅**");
        } else if (isWrongPick) {
          lines.push("- " + opt.key + ". " + opt.text + " ❌（曾误选）");
        } else {
          lines.push("- " + opt.key + ". " + opt.text);
        }
      }
      lines.push("");
    }
    return lines.join("\n").replace(/\s+$/, "") + "\n";
  }

  function download(name, text, type) {
    var blob = new Blob([text], { type: type });
    var url = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.rel = "noopener";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 1500);
  }

  async function exportMarkdown(button) {
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    try {
      var response = await fetch("data/questions.json", { cache: "no-store" });
      if (!response.ok) throw new Error("HTTP " + response.status);
      var rows = await response.json();
      if (!Array.isArray(rows)) throw new Error("invalid questions payload");
      var prefs = readMistakePrefs();
      var cards = document.querySelectorAll(".bankq-card[data-qid]");
      var selected;
      if (cards.length > 0) {
        var visibleIds = {};
        for (var i = 0; i < cards.length; i++) {
          visibleIds[cards[i].getAttribute("data-qid")] = true;
        }
        selected = rows.filter(function (row) {
          return !!visibleIds[row.id];
        });
      } else {
        var input = document.querySelector('input[name="q"]');
        var query = input ? input.value : new URLSearchParams(location.search).get("q") || "";
        var mistakeTab = document.querySelector("[data-filter-mistakes]");
        var onlyMistakes = mistakeTab
          ? mistakeTab.getAttribute("aria-selected") === "true"
          : new URLSearchParams(location.search).get("mistakes") === "1";
        var terms = termsOf(query);
        selected = rows.filter(function (row) {
          return matchesRow(row, terms, onlyMistakes, prefs);
        });
      }
      download("银行职员考试题库.md", markdownFor(selected, prefs), "text/markdown;charset=utf-8");
    } catch (error) {
      console.error(error);
    } finally {
      button.disabled = false;
      button.removeAttribute("aria-busy");
    }
  }

  var initial = readStoredTheme();
  if (!initial) {
    initial =
      window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
  }
  applyTheme(initial, false);

  document.addEventListener("click", function (event) {
    var target = event.target instanceof Element ? event.target : null;
    if (!target) return;
    var themeButton = target.closest("[data-theme-toggle]");
    if (themeButton) {
      event.preventDefault();
      applyTheme(currentTheme() === "dark" ? "light" : "dark", true);
      return;
    }
    var mdButton = target.closest("#export-md");
    if (mdButton) {
      event.preventDefault();
      exportMarkdown(mdButton);
      return;
    }
    if (target.closest("#print-page")) {
      event.preventDefault();
      window.print();
    }
  });

  if (window.matchMedia) {
    var media = window.matchMedia("(prefers-color-scheme: dark)");
    var onChange = function (event) {
      if (!readStoredTheme()) applyTheme(event.matches ? "dark" : "light", false);
    };
    if (media.addEventListener) media.addEventListener("change", onChange);
    else if (media.addListener) media.addListener(onChange);
  }
})();
