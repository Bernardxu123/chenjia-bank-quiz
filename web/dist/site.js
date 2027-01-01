(function () {
  var KEY = "bankq-theme";
  var root = document.documentElement;

  function currentTheme() {
    return root.getAttribute("data-theme") === "dark" ? "dark" : "light";
  }

  function readStored() {
    try {
      var value = localStorage.getItem(KEY) || localStorage.getItem("bw:data-theme");
      return value === "light" || value === "dark" ? value : null;
    } catch (e) {
      return null;
    }
  }

  function applyTheme(theme, persist) {
    root.setAttribute("data-theme", theme);
    if (persist) {
      try {
        localStorage.setItem(KEY, theme);
      } catch (e) {}
    }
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

  function matches(row, terms) {
    var answers = Array.isArray(row.correct_answer) ? row.correct_answer.join(" ") : "";
    var keywords = Array.isArray(row.keywords) ? row.keywords.join(" ") : "";
    var hay = normalize([row.question || "", answers, keywords].join(" "));
    for (var i = 0; i < terms.length; i++) {
      if (hay.indexOf(terms[i]) === -1) return false;
    }
    return true;
  }

  function markdownFor(rows) {
    var lines = ["# 银行职员考试题库", ""];
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      var answers = Array.isArray(row.correct_answer) ? row.correct_answer : [];
      lines.push("## " + row.id, "", row.question, "");
      if (answers.length === 1) {
        lines.push("**答案：** " + answers[0], "");
      } else {
        lines.push("**答案：**", "");
        for (var j = 0; j < answers.length; j++) lines.push((j + 1) + ". " + answers[j]);
        lines.push("");
      }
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
      var input = document.querySelector('input[name="q"]');
      var query = input ? input.value : (new URLSearchParams(location.search).get("q") || "");
      var terms = termsOf(query);
      var selected = rows.filter(function (row) {
        return !terms.length || matches(row, terms);
      });
      download("银行职员考试题库.md", markdownFor(selected), "text/markdown;charset=utf-8");
    } catch (error) {
      console.error(error);
      alert("导出 Markdown 失败，请确认题库数据可访问。");
    } finally {
      button.disabled = false;
      button.removeAttribute("aria-busy");
    }
  }

  if (!root.getAttribute("data-theme")) {
    applyTheme(readStored() || (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"), false);
  }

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
      if (!readStored()) applyTheme(event.matches ? "dark" : "light", false);
    };
    if (media.addEventListener) media.addEventListener("change", onChange);
    else if (media.addListener) media.addListener(onChange);
  }
})();
