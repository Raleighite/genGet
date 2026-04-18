// === WEIGHT SLIDERS (Combined tab) ===
const stravaWeightSlider = document.getElementById("strava-weight");
const reWeightSlider = document.getElementById("re-weight");
const stravaWeightVal = document.getElementById("strava-weight-val");
const reWeightVal = document.getElementById("re-weight-val");

stravaWeightSlider.addEventListener("input", () => {
    const val = parseInt(stravaWeightSlider.value);
    stravaWeightVal.textContent = val;
    reWeightSlider.value = 100 - val;
    reWeightVal.textContent = 100 - val;
});

// === FETCH STRAVA SEGMENTS (independent) ===
document.getElementById("btn-fetch-strava").addEventListener("click", async () => {
    if (!selectedBounds) return;

    const btn = document.getElementById("btn-fetch-strava");
    const loading = document.getElementById("strava-loading");
    const results = document.getElementById("strava-results");

    btn.disabled = true;
    loading.classList.remove("d-none");
    results.classList.add("d-none");

    const activityTypes = [];
    if (document.getElementById("chk-riding").checked) activityTypes.push("riding");
    if (document.getElementById("chk-running").checked) activityTypes.push("running");

    try {
        const resp = await fetch("/api/segments", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                bounds: selectedBounds,
                activity_types: activityTypes,
                fetch_details: true,
            }),
        });

        if (resp.status === 401) { window.location.href = "/auth/login"; return; }
        if (resp.status === 429) { alert("Strava rate limit reached. Try again later."); return; }

        const data = await resp.json();
        displaySegments(data.segments);

        // Populate sidebar list
        document.getElementById("strava-count").textContent = `${data.count} segments`;
        const list = document.getElementById("strava-list");
        list.innerHTML = "";

        data.segments.forEach((seg) => {
            const item = document.createElement("div");
            item.className = "small p-1 border-bottom";
            const isRide = seg.activity_type === "riding";
            item.innerHTML = `
                <span class="legend-dot" style="background:${isRide ? "#ff6600" : "#0066ff"};"></span>
                <strong>${seg.name}</strong>
                <span class="text-muted">${(seg.distance / 1000).toFixed(1)} km</span>
            `;
            item.style.cursor = "pointer";
            item.addEventListener("click", () => {
                if (seg.start_latlng) {
                    const [lng, lat] = seg.start_latlng.coordinates;
                    map.setView([lat, lng], 14);
                }
            });
            list.appendChild(item);
        });

        results.classList.remove("d-none");
    } catch (err) {
        alert("Failed to fetch segments: " + err.message);
    } finally {
        loading.classList.add("d-none");
        btn.disabled = false;
    }
});

// === FETCH REAL ESTATE DATA (independent) ===
document.getElementById("btn-fetch-re").addEventListener("click", async () => {
    if (!selectedBounds) return;

    const btn = document.getElementById("btn-fetch-re");
    const loading = document.getElementById("re-loading");
    const results = document.getElementById("re-results");

    btn.disabled = true;
    loading.classList.remove("d-none");
    results.classList.add("d-none");

    try {
        const [swLat, swLng, neLat, neLng] = selectedBounds;
        const resp = await fetch(`/api/real-estate?sw_lat=${swLat}&sw_lng=${swLng}&ne_lat=${neLat}&ne_lng=${neLng}`);

        if (resp.status === 401) { window.location.href = "/auth/login"; return; }

        const data = await resp.json();
        displayRealEstate(data.data);

        // Populate sidebar list sorted by price (cheapest first)
        const sorted = [...data.data].sort((a, b) => a.current_value - b.current_value);
        document.getElementById("re-count").textContent = `${data.count} ZIP codes`;
        const list = document.getElementById("re-list");
        list.innerHTML = "";

        sorted.forEach((re) => {
            const item = document.createElement("div");
            item.className = "small p-1 border-bottom d-flex justify-content-between";
            const yoy = re.yoy_change_pct !== null ? `${re.yoy_change_pct > 0 ? "+" : ""}${re.yoy_change_pct.toFixed(1)}%` : "";
            item.innerHTML = `
                <span><strong>${re.zip_code}</strong> ${re.city || ""}</span>
                <span>$${(re.current_value / 1000).toFixed(0)}K <small class="text-muted">${yoy}</small></span>
            `;
            item.style.cursor = "pointer";
            item.addEventListener("click", () => {
                if (re.location) {
                    const [lng, lat] = re.location.coordinates;
                    map.setView([lat, lng], 13);
                }
            });
            list.appendChild(item);
        });

        results.classList.remove("d-none");
    } catch (err) {
        alert("Failed to load prices: " + err.message);
    } finally {
        loading.classList.add("d-none");
        btn.disabled = false;
    }
});

// === COMBINED ANALYSIS ===
document.getElementById("btn-analyze").addEventListener("click", async () => {
    if (!selectedBounds) return;

    const loading = document.getElementById("loading");
    const results = document.getElementById("results");
    const btn = document.getElementById("btn-analyze");

    loading.classList.remove("d-none");
    results.classList.add("d-none");
    btn.disabled = true;

    const stravaWeight = parseInt(stravaWeightSlider.value) / 100;
    const reWeight = 1 - stravaWeight;

    try {
        const response = await fetch("/api/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                bounds: selectedBounds,
                strava_weight: stravaWeight,
                re_weight: reWeight,
            }),
        });

        if (response.status === 401) { window.location.href = "/auth/login"; return; }
        if (response.status === 429) { alert("Strava rate limit reached."); return; }

        const data = await response.json();
        if (data.error) { alert("Error: " + data.error); return; }

        displayOpportunityZones(data.opportunity_zones);

        document.getElementById("results-count").textContent = `${data.total_scored} scored`;
        const container = document.getElementById("results-list");
        container.innerHTML = "";

        if (data.opportunity_zones.length === 0) {
            container.innerHTML = `<p class="text-muted small">No results. Make sure you've fetched Strava segments and imported Zillow data first.</p>`;
        }

        data.opportunity_zones.slice(0, 25).forEach((zone, idx) => {
            const card = document.createElement("div");
            card.className = "card mb-2 result-card";
            card.innerHTML = `
                <div class="card-body p-2">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <strong>#${idx + 1}</strong> ZIP ${zone.zip_code}
                            <small class="text-muted ms-1">${zone.city || ""}</small>
                        </div>
                        <span class="badge" style="background-color: ${getOpportunityColor(zone.opportunity_score)}; color: ${zone.opportunity_score > 0.4 && zone.opportunity_score <= 0.6 ? '#333' : '#fff'}">
                            ${(zone.opportunity_score * 100).toFixed(0)}%
                        </span>
                    </div>
                    <small class="text-muted">
                        ${zone.segment_count} segments |
                        ${(zone.total_athletes || 0).toLocaleString()} athletes |
                        $${((zone.median_home_value || 0) / 1000).toFixed(0)}K
                    </small>
                    <div class="mt-1">
                        <div class="d-flex align-items-center gap-1">
                            <small style="width:50px" class="text-muted">Strava</small>
                            <div class="progress flex-grow-1" style="height:4px;">
                                <div class="progress-bar" style="width:${zone.strava_score * 100}%;background:#fc4c02;"></div>
                            </div>
                        </div>
                        <div class="d-flex align-items-center gap-1">
                            <small style="width:50px" class="text-muted">Afford.</small>
                            <div class="progress flex-grow-1" style="height:4px;">
                                <div class="progress-bar bg-info" style="width:${zone.re_score * 100}%"></div>
                            </div>
                        </div>
                    </div>
                </div>
            `;
            card.style.cursor = "pointer";
            card.addEventListener("click", () => {
                const [lng, lat] = zone.location.coordinates;
                map.setView([lat, lng], 13);
            });
            container.appendChild(card);
        });

        results.classList.remove("d-none");
    } catch (err) {
        alert("Analysis failed: " + err.message);
    } finally {
        loading.classList.add("d-none");
        btn.disabled = false;
    }
});
