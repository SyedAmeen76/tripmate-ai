const form = document.getElementById("planner-form");
const currencySelect = document.getElementById("currency-select");
const currencySymbol = document.getElementById("currency-symbol");
const profileBtn = document.getElementById("profile-btn");
const menuBtn = document.getElementById("menu-btn");
const navDrawer = document.getElementById("nav-drawer");
const nlToggleBtn = document.getElementById("nl-toggle-btn");
const nlPanel = document.getElementById("nl-panel");
const nlQuery = document.getElementById("nl-query");
const resetThreadBtn = document.getElementById("reset-thread-btn");
const threadDisplay = document.getElementById("thread-id-display");
const statusBanner = document.getElementById("status-banner");
const resultsContainer = document.getElementById("results-container");

let currentThreadId = null;

function toggleDrawer() {
  const isHidden = navDrawer.classList.contains("hidden");
  navDrawer.classList.toggle("hidden", !isHidden);
  menuBtn.setAttribute("aria-expanded", String(isHidden));
}

if (profileBtn) {
  profileBtn.addEventListener("click", toggleDrawer);
}

if (menuBtn) {
  menuBtn.addEventListener("click", toggleDrawer);
}

// Update budget symbol when currency changes
currencySelect.addEventListener("change", () => {
  currencySymbol.textContent = currencySelect.value === "USD" ? "$" : "₹";
});

// Toggle natural-language notes panel
nlToggleBtn.addEventListener("click", () => {
  nlPanel.classList.toggle("hidden");
});

// Reset thread session
resetThreadBtn.addEventListener("click", () => {
  currentThreadId = null;
  threadDisplay.textContent = "new-session";
});

// Clicking any destination card populates the form
document.querySelectorAll(".dest-card").forEach((card) => {
  card.addEventListener("click", () => {
    document.getElementById("origin-input").value = card.dataset.origin;
    document.getElementById("destination-input").value = card.dataset.dest;
    document.getElementById("days-input").value = card.dataset.days;
    if (currencySelect.value === "INR") {
      document.getElementById("budget-input").value = card.dataset.budget;
    }
    document.getElementById("planner-form").scrollIntoView({ behavior: "smooth", block: "center" });
  });
});

function formatMoney(amount, currency) {
  const sym = currency === "USD" ? "$" : "₹";
  return `${sym}${Number(amount || 0).toLocaleString()}`;
}

function renderResults(data) {
  if (data.thread_id) {
    currentThreadId = data.thread_id;
    threadDisplay.textContent = data.thread_id;
  }

  const curr = data.budget_summary?.currency || currencySelect.value;
  const budget = data.budget_summary?.budget ?? 0;
  const estimated = data.budget_summary?.estimated_total ?? 0;
  const shortfall = data.budget_summary?.shortfall ?? 0;

  const flightTag = data.flights_source || "demo";
  const hotelTag = data.hotels_source || "demo";

  const flightsHtml = (data.flights || [])
    .map(
      (f) => `
      <div class="item-box">
        <strong>${f.airline} (${f.flight_code})</strong> — ${f.route}<br/>
        <span>Schedule: ${f.schedule} · Est. Fare: ${formatMoney(f.estimated_fare, curr)}</span>
      </div>`
    )
    .join("");

  const hotelsHtml = (data.hotels || [])
    .map(
      (h) => `
      <div class="item-box">
        <strong>${h.name}</strong> (${h.area})<br/>
        <span>${formatMoney(h.price_per_night, curr)}/night · ${h.notes}</span>
      </div>`
    )
    .join("");

  const stepIcons = ["✈️", "🏛️", "🗺️", "🍽️", "🌍"];
  const itineraryHtml = (data.itinerary || [])
    .map((day, idx) => {
      const stepNum = String(day.day || idx + 1).padStart(2, "0");
      const icon = stepIcons[idx % stepIcons.length];
      return `
      <div class="timeline-row">
        <div class="timeline-left">
          <h3>Day ${stepNum}</h3>
          <p>${day.title}</p>
        </div>
        <div class="timeline-node">
          <div class="timeline-circle">
            <small>STEP</small>
            <span>${stepNum}</span>
          </div>
        </div>
        <div class="timeline-card">
          <div>
            <h4>${day.title}</h4>
            <p>${day.details}</p>
          </div>
          <span class="timeline-icon" aria-hidden="true">${icon}</span>
        </div>
      </div>`;
    })
    .join("");

  const shortfallHtml =
    shortfall > 0
      ? `<div class="shortfall-alert">
           Budget Shortfall Alert: Estimated cost (${formatMoney(estimated, curr)}) exceeds your
           ${formatMoney(budget, curr)} budget by ${formatMoney(shortfall, curr)}.
         </div>`
      : `<div class="item-box">
           <strong>Within Budget:</strong> Estimated ${formatMoney(estimated, curr)} vs. budget ${formatMoney(budget, curr)}.
         </div>`;

  resultsContainer.innerHTML = `
    <article class="result-card">
      <h2>Budget &amp; Trip Summary <span class="tag tag-estimate">estimate</span></h2>
      <div class="item-list">
        <div class="item-box">
          <strong>Route:</strong> ${data.origin} → ${data.destination} (${data.dates_or_days}, ${data.travelers} travelers)
        </div>
        ${shortfallHtml}
      </div>
    </article>

    <article class="result-card">
      <h2>Flight Options <span class="tag tag-${flightTag}">${flightTag}</span></h2>
      <div class="item-list">${flightsHtml || "<p>No flight rows returned.</p>"}</div>
    </article>

    <article class="result-card">
      <h2>Hotel Suggestions <span class="tag tag-${hotelTag}">${hotelTag}</span></h2>
      <div class="item-list">${hotelsHtml || "<p>No hotel leads returned.</p>"}</div>
    </article>

    <article class="result-card">
      <h2>Recommendations &amp; Tips</h2>
      <div class="item-list">
        <div class="item-box">${data.recommendation || "Balanced flight-and-stay plan generated."}</div>
      </div>
    </article>

    <article class="result-card full-width">
      <h2>Day-by-Day Itinerary <span class="tag tag-${flightTag}">${data.itinerary?.length || 0} Days</span></h2>
        <div class="timeline">${itineraryHtml || "<p>Itinerary unavailable.</p>"}
      </div>
    </article>
  `;

  resultsContainer.classList.remove("hidden");
  resultsContainer.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const payload = {
    origin: document.getElementById("origin-input").value.trim(),
    destination: document.getElementById("destination-input").value.trim(),
    dates_or_days: document.getElementById("days-input").value.trim(),
    travelers: Number(document.getElementById("travelers-input").value),
    budget: Number(document.getElementById("budget-input").value),
    currency: currencySelect.value,
    natural_query: nlQuery.value.trim() || null,
    thread_id: currentThreadId,
  };

  statusBanner.classList.remove("hidden");
  statusBanner.textContent =
    "Running multi-agent workflow: checking flights → researching stays → building itinerary → checking budget...";
  resultsContainer.classList.add("hidden");

  try {
    const res = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Failed to generate travel plan.");
    }
    statusBanner.textContent = `Plan ready (Thread: ${data.thread_id || "n/a"})`;
    renderResults(data);
  } catch (err) {
    statusBanner.textContent = `Error: ${err.message}`;
  }
});