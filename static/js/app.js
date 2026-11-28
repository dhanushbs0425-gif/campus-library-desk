/* app.js - Client-side UX interactions for Campus Library Desk */

document.addEventListener("DOMContentLoaded", () => {
  // 1. Auto-dismiss toast notifications
  document.querySelectorAll(".toast").forEach((toast) => {
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateY(-6px)";
      toast.style.transition = "all 0.25s ease";
      setTimeout(() => toast.remove(), 260);
    }, 4500);
  });

  // 2. Password visibility toggle
  const pwToggle = document.getElementById("pwToggleBtn");
  const pwInput = document.getElementById("passwordInput");
  if (pwToggle && pwInput) {
    pwToggle.addEventListener("click", () => {
      const hidden = pwInput.type === "password";
      pwInput.type = hidden ? "text" : "password";
      pwToggle.textContent = hidden ? "Hide" : "Show";
    });
  }

  // 3. Modal management (open / close / Escape)
  window.openModal = function (id) {
    const el = document.getElementById(id);
    if (el) {
      el.classList.add("open");
      const firstInput = el.querySelector("input:not([type=hidden]):not([readonly])");
      if (firstInput) setTimeout(() => firstInput.focus(), 40);
    }
  };

  window.closeModal = function (id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
  };

  document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.classList.remove("open");
    });
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.querySelectorAll(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f") {
      const searchBox = document.getElementById("liveTableSearch");
      if (searchBox) {
        e.preventDefault();
        searchBox.focus();
        searchBox.select();
      }
    }
  });

  // 4. Edit Book modal hydration
  document.querySelectorAll("[data-edit-book]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const form = document.getElementById("editBookForm");
      if (!form) return;
      form.action = btn.dataset.action;
      document.getElementById("editBookCode").value = btn.dataset.code || "";
      document.getElementById("editBookTitle").value = btn.dataset.title || "";
      document.getElementById("editBookAuthor").value = btn.dataset.author || "";
      document.getElementById("editBookCategory").value = btn.dataset.category || "General";
      document.getElementById("editBookCopies").value = btn.dataset.copies || "1";
      window.openModal("editBookModal");
    });
  });

  // 5. Return Book confirmation modal hydration
  document.querySelectorAll("[data-return-book]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const form = document.getElementById("returnBookForm");
      if (!form) return;
      form.action = btn.dataset.action;
      document.getElementById("retIssueId").textContent = "#" + btn.dataset.issueId;
      document.getElementById("retBookTitle").textContent = `[${btn.dataset.code}] ${btn.dataset.title}`;
      document.getElementById("retStudentName").textContent = btn.dataset.student;
      document.getElementById("retDueDate").textContent = btn.dataset.due;
      document.getElementById("retOverdueDays").textContent = btn.dataset.overdue + " day(s)";
      document.getElementById("retFineAmount").textContent = "₹" + btn.dataset.fine;
      window.openModal("returnBookModal");
    });
  });

  // 6. Live Student Quota indicator on Issue Book form
  const stuSelect = document.getElementById("issueStudentSelect");
  const quotaBox = document.getElementById("studentQuotaBanner");
  if (stuSelect && quotaBox) {
    const updateQuota = () => {
      const opt = stuSelect.options[stuSelect.selectedIndex];
      if (!opt) return;
      const active = parseInt(opt.dataset.active || "0", 10);
      const maxBooks = parseInt(opt.dataset.max || "3", 10);
      const overdue = parseInt(opt.dataset.overdue || "0", 10);
      const name = opt.dataset.name || "Student";
      const remaining = Math.max(0, maxBooks - active);

      if (remaining === 0) {
        quotaBox.className = "quota-banner quota-full";
        quotaBox.innerHTML = `<span>⚠ <strong>${name}</strong> has reached the limit of ${maxBooks}/${maxBooks} active books. A book must be returned first.</span><span>0 slots left</span>`;
      } else {
        const overdueNote = overdue > 0 ? ` • ⚠ ${overdue} overdue` : "";
        quotaBox.className = "quota-banner quota-ok";
        quotaBox.innerHTML = `<span>✔ <strong>${name}</strong> currently holds ${active}/${maxBooks} active book(s)${overdueNote}</span><span>${remaining} slot(s) available</span>`;
      }
    };
    stuSelect.addEventListener("change", updateQuota);
    updateQuota();
  }

  // 7. Instant client-side live table search
  const liveSearch = document.getElementById("liveTableSearch");
  const targetTable = document.querySelector("[data-searchable-table]");
  if (liveSearch && targetTable) {
    liveSearch.addEventListener("input", () => {
      const term = liveSearch.value.trim().toLowerCase();
      targetTable.querySelectorAll("tbody tr").forEach((row) => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(term) ? "" : "none";
      });
    });
  }

  // 8. Click-to-sort table columns
  document.querySelectorAll("table.data-table").forEach((table) => {
    const headers = table.querySelectorAll("thead th.sortable");
    headers.forEach((th) => {
      th.dataset.baseLabel = th.textContent.trim();
      th.addEventListener("click", () => {
        const colIdx = Array.from(th.parentElement.children).indexOf(th);
        const tbody = table.querySelector("tbody");
        const rows = Array.from(tbody.querySelectorAll("tr"));
        const isNumeric = th.dataset.sortType === "number";
        const desc = th.dataset.sortDir === "asc";

        headers.forEach((h) => {
          h.dataset.sortDir = "";
          h.textContent = h.dataset.baseLabel;
        });

        th.dataset.sortDir = desc ? "desc" : "asc";
        th.textContent = th.dataset.baseLabel + (desc ? " ▼" : " ▲");

        rows.sort((a, b) => {
          const aRaw = (a.children[colIdx]?.textContent || "").trim();
          const bRaw = (b.children[colIdx]?.textContent || "").trim();
          if (isNumeric) {
            const aNum = parseFloat(aRaw.replace(/[^0-9.-]/g, "")) || 0;
            const bNum = parseFloat(bRaw.replace(/[^0-9.-]/g, "")) || 0;
            return desc ? bNum - aNum : aNum - bNum;
          }
          return desc ? bRaw.localeCompare(aRaw) : aRaw.localeCompare(bRaw);
        });

        rows.forEach((r) => tbody.appendChild(r));
      });
    });
  });
});
