/* global fetch */
(function () {
  "use strict";

  const OVERVIEW_ENDPOINT = "/api/v1/dashboard/overview";
  const STATUS_ORDER = ["pending", "confirmed", "rescheduled", "completed", "cancelled", "no_show"];
  const STATUS_LABELS = {
    pending: "Pending",
    confirmed: "Confirmed",
    completed: "Completed",
    cancelled: "Cancelled",
    rescheduled: "Rescheduled",
    no_show: "No-show",
  };

  let currentAbortController = null;
  let currentRows = [];

  function byId(id) {
    return document.getElementById(id);
  }

  function numeric(value) {
    const number = Number(value);
    return Number.isFinite(number) ? number : 0;
  }

  function formatNumber(value) {
    return new Intl.NumberFormat("en").format(numeric(value));
  }

  function normaliseStatus(value) {
    const normalised = String(value || "unknown").trim().toLowerCase().replace(/[\s-]+/g, "_");
    return normalised === "no_shows" ? "no_show" : normalised;
  }

  function statusLabel(value) {
    const key = normaliseStatus(value);
    return STATUS_LABELS[key] || key.replace(/_/g, " ").replace(/\b\w/g, (character) => character.toUpperCase());
  }

  function statusClass(value) {
    const key = normaliseStatus(value);
    return STATUS_ORDER.includes(key) ? key.replace("_", "-") : "default";
  }

  function setLoading(isLoading) {
    document.body.classList.toggle("is-loading", isLoading);
    document.querySelectorAll(".js-refresh").forEach((button) => {
      button.disabled = isLoading;
      button.setAttribute("aria-busy", String(isLoading));
    });
  }

  function setError(visible, detail) {
    const alert = byId("dashboard-error");
    if (!alert) return;
    alert.hidden = !visible;
    if (visible && detail) {
      const message = alert.querySelector("span");
      if (message) message.textContent = detail;
    }
  }

  function setMetrics(metrics) {
    document.querySelectorAll("[data-metric]").forEach((element) => {
      const name = element.dataset.metric;
      element.textContent = formatNumber(metrics && metrics[name]);
    });
  }

  function formatDateTime(value) {
    if (!value) return "Not scheduled";
    const rawValue = String(value);
    const naiveDateMatch = rawValue.match(/^(\d{4})-(\d{2})-(\d{2})[T\s](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?$/);
    const hasTimeZone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(rawValue);
    const parsed = naiveDateMatch && !hasTimeZone
      ? new Date(Date.UTC(
        Number(naiveDateMatch[1]),
        Number(naiveDateMatch[2]) - 1,
        Number(naiveDateMatch[3]),
        Number(naiveDateMatch[4]),
        Number(naiveDateMatch[5]),
        Number(naiveDateMatch[6] || 0),
      ))
      : new Date(rawValue);
    if (Number.isNaN(parsed.getTime())) {
      return rawValue.replace("T", " ").replace(/:\d{2}(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d)?$/, "");
    }
    return new Intl.DateTimeFormat("en-GB", {
      timeZone: naiveDateMatch && !hasTimeZone ? "UTC" : "Africa/Cairo",
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      hour12: true,
    }).format(parsed);
  }

  function renderStatusBadge(status) {
    const badge = document.createElement("span");
    badge.className = `nv-status-badge nv-status-badge--${statusClass(status)}`;
    badge.textContent = statusLabel(status);
    return badge;
  }

  function createPatientCell(appointment) {
    const cell = document.createElement("td");
    cell.className = "nv-patient-cell";
    const name = document.createElement("strong");
    name.textContent = appointment.patient_name || "Unnamed patient";
    const phone = document.createElement("span");
    phone.textContent = appointment.phone_number || `Appointment #${appointment.id || "-"}`;
    cell.append(name, phone);
    return cell;
  }

  function renderAppointmentRows(rows) {
    const body = byId("appointments-body");
    if (!body) return;
    body.replaceChildren();

    if (!rows.length) {
      const tr = document.createElement("tr");
      tr.className = "nv-table-empty";
      const td = document.createElement("td");
      td.colSpan = 4;
      td.textContent = "No appointments have been recorded yet.";
      tr.append(td);
      body.append(tr);
      return;
    }

    rows.forEach((appointment) => {
      const tr = document.createElement("tr");
      tr.dataset.search = [
        appointment.id,
        appointment.patient_name,
        appointment.phone_number,
        appointment.visit_type,
        appointment.scheduled_for,
        appointment.status,
      ].filter(Boolean).join(" ").toLowerCase();

      const visit = document.createElement("td");
      visit.className = "nv-visit-type";
      visit.textContent = appointment.visit_type || "General visit";

      const scheduled = document.createElement("td");
      scheduled.className = "nv-appointment-date";
      scheduled.textContent = formatDateTime(appointment.scheduled_for);

      const status = document.createElement("td");
      status.append(renderStatusBadge(appointment.status));

      tr.append(createPatientCell(appointment), visit, scheduled, status);
      body.append(tr);
    });
  }

  function renderStatuses(statuses) {
    const holder = byId("status-breakdown");
    if (!holder) return;
    holder.replaceChildren();

    const supplied = statuses && typeof statuses === "object" ? statuses : {};
    const normalisedCounts = {};
    Object.entries(supplied).forEach(([key, value]) => {
      normalisedCounts[normaliseStatus(key)] = numeric(value);
    });
    const keys = [...STATUS_ORDER];
    Object.keys(normalisedCounts).forEach((key) => {
      if (!keys.includes(key)) keys.push(key);
    });

    const values = keys.map((key) => normalisedCounts[key] || 0);
    const maximum = Math.max(1, ...values);
    keys.forEach((key, index) => {
      const row = document.createElement("div");
      row.className = `nv-status-row nv-status-row--${statusClass(key)}`;

      const label = document.createElement("span");
      label.className = "nv-status-row__label";
      const dot = document.createElement("span");
      dot.className = "nv-status-row__dot";
      const name = document.createElement("span");
      name.textContent = statusLabel(key);
      label.append(dot, name);

      const track = document.createElement("span");
      track.className = "nv-status-row__track";
      const bar = document.createElement("span");
      bar.className = "nv-status-row__bar";
      bar.style.width = `${(values[index] / maximum) * 100}%`;
      track.append(bar);

      const value = document.createElement("strong");
      value.className = "nv-status-row__value";
      value.textContent = formatNumber(values[index]);
      row.append(label, track, value);
      holder.append(row);
    });
  }

  function renderUpdatedAt(value) {
    const element = byId("dashboard-updated");
    if (!element) return;
    element.textContent = value ? `Updated ${formatDateTime(value)}` : "Updated just now";
  }

  function applySearch() {
    const input = byId("appointment-search");
    const query = (input && input.value ? input.value : "").trim().toLowerCase();
    const rows = Array.from(document.querySelectorAll("#appointments-body tr[data-search]"));
    let visibleCount = 0;
    rows.forEach((row) => {
      const visible = !query || row.dataset.search.includes(query);
      row.hidden = !visible;
      if (visible) visibleCount += 1;
    });
    const empty = byId("appointments-search-empty");
    if (empty) empty.hidden = !(query && rows.length && visibleCount === 0);
  }

  function renderOverview(payload) {
    const metrics = payload && typeof payload.metrics === "object" ? payload.metrics : {};
    currentRows = Array.isArray(payload && payload.appointments) ? payload.appointments : [];
    setMetrics(metrics);
    renderStatuses(payload && payload.appointment_statuses);
    renderAppointmentRows(currentRows);
    renderUpdatedAt(payload && payload.generated_at);
    applySearch();
  }

  async function loadOverview() {
    if (currentAbortController) currentAbortController.abort();
    currentAbortController = new AbortController();
    const timeout = window.setTimeout(() => currentAbortController.abort(), 12000);
    setLoading(true);
    setError(false);

    try {
      const response = await fetch(OVERVIEW_ENDPOINT, {
        headers: { Accept: "application/json" },
        cache: "no-store",
        signal: currentAbortController.signal,
      });
      if (!response.ok) {
        throw new Error(`Dashboard request failed (${response.status})`);
      }
      const payload = await response.json();
      renderOverview(payload);
    } catch (error) {
      if (error && error.name === "AbortError") {
        setError(true, "The dashboard request took too long. Check the API and try again.");
      } else {
        setError(true, "Check that the FastAPI server is running, then try again.");
      }
    } finally {
      window.clearTimeout(timeout);
      currentAbortController = null;
      setLoading(false);
    }
  }

  function setupNavigation() {
    const mobileTriggers = document.querySelectorAll(".js-mobile-menu");
    const collapse = document.querySelector(".js-sidebar-collapse");
    const mobileBackdrop = document.querySelector(".nv-mobile-backdrop");
    const mobileMenuButton = document.querySelector("button.js-mobile-menu");

    function setMobileNavigation(open) {
      document.body.classList.toggle("nav-open", open);
      if (mobileBackdrop) mobileBackdrop.hidden = !open;
      if (mobileMenuButton) mobileMenuButton.setAttribute("aria-expanded", String(open));
    }

    try {
      document.body.classList.toggle("sidebar-collapsed", localStorage.getItem("nv-dashboard-sidebar") === "collapsed");
    } catch (_) {
      // Private browsing can deny localStorage; the dashboard still works.
    }
    mobileTriggers.forEach((trigger) => trigger.addEventListener("click", () => {
      setMobileNavigation(!document.body.classList.contains("nav-open"));
    }));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && document.body.classList.contains("nav-open")) {
        setMobileNavigation(false);
        mobileMenuButton?.focus();
      }
    });
    collapse && collapse.addEventListener("click", () => {
      document.body.classList.toggle("sidebar-collapsed");
      try {
        localStorage.setItem("nv-dashboard-sidebar", document.body.classList.contains("sidebar-collapsed") ? "collapsed" : "expanded");
      } catch (_) {
        // Persistence is optional.
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    setupNavigation();
    document.querySelectorAll(".js-refresh").forEach((button) => button.addEventListener("click", loadOverview));
    const search = byId("appointment-search");
    if (search) search.addEventListener("input", applySearch);
    loadOverview();
  });
}());
