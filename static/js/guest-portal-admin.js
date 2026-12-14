(() => {
  "use strict";

  const select = document.getElementById("guestPortalRoom");
  if (!select) return;
  const status = document.getElementById("guestPortalAdminStatus");
  const tbody = document.getElementById("guestPortalTokenList");
  const generated = document.getElementById("guestPortalGenerated");
  let lastQr = null;

  function showStatus(message, isError = false) {
    status.textContent = message;
    status.className = `alert mt-3 mb-2 ${isError ? "alert-danger" : "alert-success"}`;
  }

  async function api(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: {
        Authorization: `Bearer ${getToken()}`,
        "Content-Type": "application/json",
        ...(options.headers || {})
      }
    });
    if (!response.ok) throw new Error(String(response.status));
    return response.status === 204 ? null : response.json();
  }

  function date(value) {
    if (!value) return "—";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? "—" : parsed.toLocaleDateString();
  }

  async function loadRooms() {
    const rooms = await api("/api/admin/guest-portal/rooms");
    rooms.forEach((room) => {
      const option = document.createElement("option");
      option.value = room.id;
      option.textContent = `Room ${room.label}`;
      select.appendChild(option);
    });
  }

  async function loadTokens() {
    const tokens = await api("/api/admin/guest-portal/tokens");
    tbody.replaceChildren();
    if (!tokens.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 5;
      cell.className = "text-muted";
      cell.textContent = "No guest portal QRs have been issued.";
      row.appendChild(cell);
      tbody.appendChild(row);
      return;
    }
    tokens.forEach((token) => {
      const row = document.createElement("tr");
      const values = [token.room ? `Room ${token.room}` : "Hotel-wide", date(token.created_at), date(token.expires_at)];
      values.forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      });
      const state = document.createElement("td");
      state.textContent = token.revoked ? "Revoked" : token.expired ? "Expired" : "Active";
      row.appendChild(state);
      const actionCell = document.createElement("td");
      if (!token.revoked && !token.expired) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "btn btn-sm btn-outline-danger";
        button.textContent = "Revoke";
        button.addEventListener("click", async () => {
          if (!window.confirm("Revoke this guest portal QR? Printed copies will stop working.")) return;
          button.disabled = true;
          try {
            await api(`/api/admin/guest-portal/tokens/${encodeURIComponent(token.public_id)}`, { method: "DELETE" });
            showStatus("Guest portal QR revoked.");
            await loadTokens();
          } catch (_) {
            button.disabled = false;
            showStatus("Could not revoke this QR. Please try again.", true);
          }
        });
        actionCell.appendChild(button);
      }
      row.appendChild(actionCell);
      tbody.appendChild(row);
    });
  }

  document.getElementById("guestPortalGenerate").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    status.classList.add("d-none");
    try {
      const roomId = select.value ? Number(select.value) : null;
      const result = await api("/api/admin/guest-portal/tokens", {
        method: "POST",
        body: JSON.stringify({ room_id: roomId, expires_in_days: Number(document.getElementById("guestPortalExpiry").value) })
      });
      const label = result.room ? `Guest portal · Room ${result.room}` : "Hotel-wide guest portal";
      document.getElementById("guestPortalGeneratedRoom").textContent = label;
      document.getElementById("guestPortalUrl").value = result.portal_url;
      generated.hidden = false;
      if (typeof QRCode !== "function") throw new Error("QR library unavailable");
      const output = document.getElementById("guestPortalQrOutput");
      output.replaceChildren();
      new QRCode(output, {
        text: result.portal_url,
        width: 360,
        height: 360,
        correctLevel: QRCode.CorrectLevel.M
      });
      lastQr = result.portal_url;
      showStatus("QR generated. The secret link is shown once; revoke and regenerate it if it is lost.");
      await loadTokens();
    } catch (_) {
      showStatus("Could not generate a guest portal QR. Check that the selected room is active.", true);
    } finally { button.disabled = false; }
  });

  document.getElementById("guestPortalCopy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(document.getElementById("guestPortalUrl").value);
      showStatus("Portal URL copied.");
    } catch (_) { showStatus("Copy is unavailable. Select and copy the URL field.", true); }
  });
  document.getElementById("guestPortalDownload").addEventListener("click", () => {
    const output = document.getElementById("guestPortalQrOutput");
    const image = output.querySelector("img");
    const canvas = output.querySelector("canvas");
    const dataUrl = image?.src || canvas?.toDataURL("image/png");
    if (!dataUrl) { showStatus("QR image is not ready yet.", true); return; }
    const link = document.createElement("a");
    link.href = dataUrl;
    link.download = "nanabb-guest-portal-qr.png";
    link.click();
  });
  document.getElementById("guestPortalPrint").addEventListener("click", () => {
    if (!lastQr) return;
    document.body.classList.add("guest-portal-printing");
    const clean = () => document.body.classList.remove("guest-portal-printing");
    window.addEventListener("afterprint", clean, { once: true });
    window.print();
    window.setTimeout(clean, 3000);
  });

  Promise.all([loadRooms(), loadTokens()]).catch(() => {
    showStatus("Could not load guest portal QR settings. Please refresh the page.", true);
  });
})();
