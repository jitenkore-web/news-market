"""Universal client-side CSV & Watchlist Export Bar for HTML Scanner Dashboards.

Adds a sleek sticky top toolbar to any generated HTML report with:
  - Full CSV download (exports visible table rows/headers, or symbol list if card-based)
  - Dhan Watchlist CSV (single column EXCHANGE:SYMBOL per line)
  - TradingView Watchlist TXT (comma-separated EXCHANGE:SYMBOL)
  - Copy TV/Dhan (comma-separated EXCHANGE:SYMBOL)
  - Copy Zerodha (comma-separated plain ticker symbols)
"""

from __future__ import annotations

import re

MARKER_ID = "univ-csv-export-bar"


def _build_bar_html(report_name: str) -> str:
    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", (report_name or "scanner")).strip("_") or "scanner"
    return f"""
<!-- Universal CSV / Watchlist Export Bar -->
<style>
  #{MARKER_ID} {{
    position: sticky;
    top: 0;
    z-index: 99999;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 7px 14px;
    background: linear-gradient(90deg, #0f172a 0%, #1e293b 100%);
    border-bottom: 1px solid #334155;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.35);
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    font-size: 12px;
    color: #e2e8f0;
    line-height: 1.2;
  }}
  #{MARKER_ID} .uexp-left {{
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 600;
    color: #cbd5e1;
  }}
  #{MARKER_ID} .uexp-badge {{
    background: #0ea5e9;
    color: #082f49;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    white-space: nowrap;
  }}
  #{MARKER_ID} .uexp-actions {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }}
  #{MARKER_ID} .uexp-btn {{
    appearance: none;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    transition: transform 0.08s ease, filter 0.15s ease;
    white-space: nowrap;
    font-family: inherit;
    line-height: 1.2;
  }}
  #{MARKER_ID} .uexp-btn:hover {{ filter: brightness(1.12); }}
  #{MARKER_ID} .uexp-btn:active {{ transform: translateY(1px); }}
  #{MARKER_ID} .uexp-csv {{ background: #16a34a; color: #ffffff; border-color: #15803d; }}
  #{MARKER_ID} .uexp-dhan {{ background: #0284c7; color: #ffffff; border-color: #0369a1; }}
  #{MARKER_ID} .uexp-tv {{ background: #7c3aed; color: #ffffff; border-color: #6d28d9; }}
  #{MARKER_ID} .uexp-copy {{ background: #334155; color: #f8fafc; border-color: #475569; }}
  #{MARKER_ID} .uexp-zero {{ background: #b45309; color: #ffffff; border-color: #92400e; }}
  #univ-csv-toast {{
    position: fixed;
    bottom: 18px;
    right: 18px;
    z-index: 100000;
    max-width: 340px;
    padding: 10px 14px;
    border-radius: 8px;
    background: #0f172a;
    border: 1px solid #22c55e;
    color: #f8fafc;
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    font-size: 12.5px;
    font-weight: 500;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
    opacity: 0;
    pointer-events: none;
    transform: translateY(8px);
    transition: opacity 0.18s ease, transform 0.18s ease;
  }}
  #univ-csv-toast.show {{
    opacity: 1;
    transform: translateY(0);
  }}
  @media print {{
    #{MARKER_ID}, #univ-csv-toast {{ display: none !important; }}
  }}
</style>
<div id="{MARKER_ID}" data-report-name="{safe_name}">
  <div class="uexp-left">
    <span>📤 Export Watchlist</span>
    <span class="uexp-badge" id="uexp-count">0 symbols</span>
  </div>
  <div class="uexp-actions">
    <button type="button" class="uexp-btn uexp-csv" onclick="window.__uexp.downloadFullCsv()" title="Download full visible table as CSV (plain NSE symbols first)">⬇ Full CSV</button>
    <button type="button" class="uexp-btn uexp-dhan" onclick="window.__uexp.downloadDhanCsv()" title="Download plain NSE symbols CSV (DIVISLAB, INOXINDIA, ...)">⬇ Dhan / Clean CSV</button>
    <button type="button" class="uexp-btn uexp-tv" onclick="window.__uexp.downloadTvTxt()" title="Download NSE:SYMBOL TXT (required format for TradingView Upload list)">⬇ TradingView TXT</button>
    <button type="button" class="uexp-btn uexp-zero" onclick="window.__uexp.copyZerodha()" title="Copy plain NSE symbols (DIVISLAB, INOXINDIA, ...) for Zerodha / Dhan">📋 Copy Symbols</button>
    <button type="button" class="uexp-btn uexp-copy" onclick="window.__uexp.copyTvDhan()" title="Copy NSE:SYMBOL format for TradingView">📋 Copy TV</button>
  </div>
</div>
<div id="univ-csv-toast" role="status" aria-live="polite"></div>
"""


def _build_script_html() -> str:
    return r"""
<script>
(function() {
  if (window.__uexp) return;
  const BAR_ID = "univ-csv-export-bar";
  let toastTimer = null;

  function showToast(msg, isWarn) {
    const el = document.getElementById("univ-csv-toast");
    if (!el) return;
    el.style.borderColor = isWarn ? "#f59e0b" : "#22c55e";
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function() { el.classList.remove("show"); }, 3200);
  }

  function getReportName() {
    const bar = document.getElementById(BAR_ID);
    const raw = (bar && bar.getAttribute("data-report-name")) || document.title || "scanner";
    return raw.replace(/[^A-Za-z0-9_-]+/g, "_").replace(/^_+|_+$/g, "") || "scanner";
  }

  function getDateStamp() {
    const d = new Date();
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return y + "-" + m + "-" + day;
  }

  function isVisible(el) {
    if (!el) return false;
    if (el.hidden) return false;
    if (el.offsetParent === null) {
      const style = window.getComputedStyle(el);
      if (style.position !== "fixed") return false;
      if (style.display === "none" || style.visibility === "hidden") return false;
    }
    return true;
  }

  function extractSymbolFromHref(href) {
    if (!href) return "";
    const m = href.match(/[?&]symbol=([^&#]+)/i);
    if (!m) return "";
    try {
      return decodeURIComponent(m[1].replace(/\+/g, "%20")).trim();
    } catch (e) {
      return m[1].trim();
    }
  }

  function isAllowedExchange(sym, reportName) {
    if (!sym) return false;
    const isCrypto = /crypto|binance/i.test(reportName);
    if (isCrypto) return /^BINANCE:/i.test(sym);
    if (/^BSE:/i.test(sym) || /\.BO$/i.test(sym)) return false;
    return /^NSE:/i.test(sym);
  }

  function normalizeNseSymbol(sym, reportName) {
    if (!sym) return "";
    const isCrypto = /crypto|binance/i.test(reportName);
    if (isCrypto) return sym.trim().toUpperCase();
    const cleaned = sym.trim().toUpperCase();
    if (/^BSE:/i.test(cleaned) || /\.BO$/i.test(cleaned)) return "";
    if (/^NSE:/i.test(cleaned)) return cleaned;
    return "NSE:" + cleaned.replace(/\.NS$/i, "");
  }

  function collectSymbols(includeHiddenFallback) {
    const rname = getReportName();
    const links = document.querySelectorAll('a[href*="tradingview.com/chart"]');
    const seen = new Set();
    const list = [];
    for (let i = 0; i < links.length; i++) {
      const a = links[i];
      if (!includeHiddenFallback && !isVisible(a)) continue;
      const raw = extractSymbolFromHref(a.getAttribute("href") || a.href);
      const sym = normalizeNseSymbol(raw, rname);
      if (sym && isAllowedExchange(sym, rname) && !seen.has(sym)) {
        seen.add(sym);
        list.push(sym);
      }
    }
    if (!list.length && !includeHiddenFallback) {
      return collectSymbols(true);
    }
    return list;
  }

  function toPlainSymbol(sym) {
    const idx = sym.indexOf(":");
    return idx >= 0 ? sym.slice(idx + 1) : sym;
  }

  function csvCell(val) {
    const s = String(val == null ? "" : val).replace(/\s+/g, " ").trim();
    if (/[",\r\n]/.test(s)) {
      return '"' + s.replace(/"/g, '""') + '"';
    }
    return s;
  }

  function cleanHeader(txt) {
    return String(txt || "")
      .replace(/[▲▼↕↑↓]/g, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function triggerDownload(filename, content, mime) {
    const blob = new Blob([content], { type: mime || "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.style.display = "none";
    document.body.appendChild(a);
    a.click();
    setTimeout(function() {
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }, 200);
  }

  function findBestTable() {
    const tables = document.querySelectorAll("table");
    let best = null;
    let bestScore = 0;
    for (let i = 0; i < tables.length; i++) {
      const t = tables[i];
      if (!isVisible(t)) continue;
      const tbodyRows = t.querySelectorAll("tbody tr");
      let visCount = 0;
      for (let r = 0; r < tbodyRows.length; r++) {
        if (isVisible(tbodyRows[r])) visCount++;
      }
      if (visCount > bestScore) {
        bestScore = visCount;
        best = t;
      }
    }
    return best;
  }

  function downloadFullCsv() {
    const rname = getReportName();
    const base = rname + "_full_" + getDateStamp() + ".csv";
    const table = findBestTable();
    if (table) {
      const lines = [];
      const headerRows = table.querySelectorAll("thead tr");
      if (headerRows.length) {
        const lastH = headerRows[headerRows.length - 1];
        const ths = lastH.querySelectorAll("th, td");
        const cols = [csvCell("Symbol")];
        for (let i = 0; i < ths.length; i++) cols.push(csvCell(cleanHeader(ths[i].innerText)));
        lines.push(cols.join(","));
      }
      const rows = table.querySelectorAll("tbody tr");
      let exported = 0;
      for (let r = 0; r < rows.length; r++) {
        const tr = rows[r];
        if (!isVisible(tr)) continue;
        const cells = tr.querySelectorAll("td, th");
        if (!cells.length) continue;
        const tvLink = tr.querySelector('a[href*="tradingview.com/chart"]');
        const rawSym = tvLink ? extractSymbolFromHref(tvLink.getAttribute("href") || tvLink.href) : "";
        const normSym = normalizeNseSymbol(rawSym, rname);
        if (rawSym && !isAllowedExchange(normSym, rname)) continue;
        const plainSym = toPlainSymbol(normSym);
        const vals = [csvCell(plainSym)];
        for (let c = 0; c < cells.length; c++) vals.push(csvCell(cells[c].innerText));
        lines.push(vals.join(","));
        exported++;
      }
      if (exported > 0) {
        triggerDownload(base, "\uFEFF" + lines.join("\r\n"), "text/csv;charset=utf-8;");
        showToast("Downloaded " + exported + " clean rows -> " + base);
        return;
      }
    }
    const syms = collectSymbols(false);
    if (!syms.length) {
      showToast("No visible rows or symbols found to export.", true);
      return;
    }
    const lines = ["Symbol,TradingView_URL"];
    for (let i = 0; i < syms.length; i++) {
      const s = syms[i];
      lines.push([
        csvCell(toPlainSymbol(s)),
        csvCell("https://www.tradingview.com/chart/?symbol=" + encodeURIComponent(s))
      ].join(","));
    }
    triggerDownload(base, "\uFEFF" + lines.join("\r\n"), "text/csv;charset=utf-8;");
    showToast("Downloaded " + syms.length + " clean symbols -> " + base);
  }

  function downloadDhanCsv() {
    const syms = collectSymbols(false).map(toPlainSymbol);
    if (!syms.length) {
      showToast("No symbols found to export.", true);
      return;
    }
    const fname = getReportName() + "_symbols_" + getDateStamp() + ".csv";
    const content = syms.join("\r\n");
    triggerDownload(fname, content, "text/csv;charset=utf-8;");
    const note = syms.length > 250 ? " (Note: Dhan allows max 250 per watchlist)" : "";
    showToast("Clean Symbol CSV ready: " + syms.length + " symbols" + note, syms.length > 250);
  }

  function downloadTvTxt() {
    const syms = collectSymbols(false);
    if (!syms.length) {
      showToast("No symbols found to export.", true);
      return;
    }
    const fname = getReportName() + "_tradingview_" + getDateStamp() + ".txt";
    const content = syms.join(",");
    triggerDownload(fname, content, "text/plain;charset=utf-8;");
    showToast("TradingView TXT ready: " + syms.length + " symbols");
  }

  function copyText(text, label, count) {
    function fallback() {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand("copy");
        showToast("Copied " + count + " " + label + " symbols!");
      } catch (e) {
        showToast("Copy failed - please use download button instead.", true);
      }
      document.body.removeChild(ta);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function() {
        showToast("Copied " + count + " " + label + " symbols!");
      }).catch(fallback);
    } else {
      fallback();
    }
  }

  function copyTvDhan() {
    const syms = collectSymbols(false);
    if (!syms.length) {
      showToast("No symbols found to copy.", true);
      return;
    }
    copyText(syms.join(","), "TV/Dhan", syms.length);
  }

  function copyZerodha() {
    const syms = collectSymbols(false).map(toPlainSymbol);
    if (!syms.length) {
      showToast("No symbols found to copy.", true);
      return;
    }
    copyText(syms.join(","), "Zerodha", syms.length);
  }

  let countTimer = null;
  function updateCount() {
    const badge = document.getElementById("uexp-count");
    if (!badge) return;
    const count = collectSymbols(false).length;
    badge.textContent = count + (count === 1 ? " symbol" : " symbols");
  }
  function scheduleCount() {
    clearTimeout(countTimer);
    countTimer = setTimeout(updateCount, 280);
  }

  window.__uexp = {
    downloadFullCsv: downloadFullCsv,
    downloadDhanCsv: downloadDhanCsv,
    downloadTvTxt: downloadTvTxt,
    copyTvDhan: copyTvDhan,
    copyZerodha: copyZerodha,
    updateCount: updateCount
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function() { setTimeout(updateCount, 250); });
  } else {
    setTimeout(updateCount, 250);
  }
  document.addEventListener("click", scheduleCount, true);
  document.addEventListener("input", scheduleCount, true);
  document.addEventListener("change", scheduleCount, true);
})();
</script>
"""


def inject_csv_export(html_text: str, report_name: str = "scanner") -> str:
    """Idempotently injects the universal CSV / Watchlist Export Bar into an HTML document."""
    if not html_text or MARKER_ID in html_text:
        return html_text

    bar_html = _build_bar_html(report_name)
    script_html = _build_script_html()

    body_open = re.search(r"<body\b[^>]*>", html_text, re.IGNORECASE)
    if body_open:
        pos = body_open.end()
        html_text = html_text[:pos] + bar_html + html_text[pos:]
    else:
        html_text = bar_html + html_text

    body_close = re.search(r"</body\s*>", html_text, re.IGNORECASE)
    if body_close:
        pos = body_close.start()
        html_text = html_text[:pos] + script_html + html_text[pos:]
    else:
        html_text = html_text + script_html

    return html_text
