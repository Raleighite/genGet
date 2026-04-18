// Map initialization - centered on Raleigh, NC
const map = L.map("map").setView([35.7796, -78.6382], 10);

L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors",
    maxZoom: 18,
}).addTo(map);

// Layer groups
const segmentLayer = L.layerGroup().addTo(map);
const realEstateLayer = L.layerGroup().addTo(map);
const opportunityLayer = L.layerGroup().addTo(map);
const heatLayer = L.layerGroup().addTo(map);

// Draw controls for rectangle selection
const drawnItems = new L.FeatureGroup();
map.addLayer(drawnItems);

const drawControl = new L.Control.Draw({
    draw: {
        rectangle: {
            shapeOptions: {
                color: "#3388ff",
                weight: 2,
                fillOpacity: 0.1,
            },
        },
        polygon: false,
        circle: false,
        circlemarker: false,
        marker: false,
        polyline: false,
    },
    edit: { featureGroup: drawnItems },
});
map.addControl(drawControl);

let selectedBounds = null;

map.on("draw:created", function (event) {
    drawnItems.clearLayers();
    drawnItems.addLayer(event.layer);

    const bounds = event.layer.getBounds();
    selectedBounds = [
        bounds.getSouthWest().lat,
        bounds.getSouthWest().lng,
        bounds.getNorthEast().lat,
        bounds.getNorthEast().lng,
    ];

    // Enable all action buttons
    document.getElementById("btn-fetch-strava").disabled = false;
    document.getElementById("btn-fetch-re").disabled = false;
    document.getElementById("btn-analyze").disabled = false;
});

// Layer toggle switches
document.getElementById("toggle-segments").addEventListener("change", (e) => {
    e.target.checked ? map.addLayer(segmentLayer) : map.removeLayer(segmentLayer);
});
document.getElementById("toggle-prices").addEventListener("change", (e) => {
    e.target.checked ? map.addLayer(realEstateLayer) : map.removeLayer(realEstateLayer);
});
document.getElementById("toggle-opportunities").addEventListener("change", (e) => {
    e.target.checked ? map.addLayer(opportunityLayer) : map.removeLayer(opportunityLayer);
});
document.getElementById("toggle-heat").addEventListener("change", (e) => {
    e.target.checked ? map.addLayer(heatLayer) : map.removeLayer(heatLayer);
});

// Color scales
function getOpportunityColor(score) {
    if (score > 0.8) return "#1a9850";
    if (score > 0.6) return "#91cf60";
    if (score > 0.4) return "#fee08b";
    if (score > 0.2) return "#fc8d59";
    return "#d73027";
}

function getPriceColor(value, min, max) {
    const ratio = (value - min) / (max - min || 1);
    // Blue (affordable) -> Red (expensive)
    if (ratio < 0.2) return "#2b83ba";
    if (ratio < 0.4) return "#abdda4";
    if (ratio < 0.6) return "#ffffbf";
    if (ratio < 0.8) return "#fdae61";
    return "#d7191c";
}

// === STRAVA DISPLAY ===
function displaySegments(segments) {
    segmentLayer.clearLayers();
    heatLayer.clearLayers();
    const heatData = [];

    segments.forEach((seg) => {
        if (seg.start_latlng) {
            const [lng, lat] = seg.start_latlng.coordinates;
            const isRide = seg.activity_type === "riding";
            const marker = L.circleMarker([lat, lng], {
                radius: 6,
                fillColor: isRide ? "#ff6600" : "#0066ff",
                color: "#fff",
                weight: 1,
                fillOpacity: 0.85,
            });
            const efforts = seg.effort_count ? seg.effort_count.toLocaleString() : "?";
            const athletes = seg.athlete_count ? seg.athlete_count.toLocaleString() : "?";
            marker.bindPopup(`
                <strong>${seg.name}</strong><br>
                Type: ${isRide ? "Cycling" : "Running"}<br>
                Distance: ${(seg.distance / 1000).toFixed(1)} km<br>
                Efforts: ${efforts}<br>
                Athletes: ${athletes}
            `);
            segmentLayer.addLayer(marker);
            heatData.push([lat, lng, seg.effort_count || 1]);
        }
    });

    if (heatData.length > 0) {
        const heat = L.heatLayer(heatData, {
            radius: 30,
            blur: 20,
            maxZoom: 13,
            gradient: { 0.2: "blue", 0.4: "cyan", 0.6: "lime", 0.8: "yellow", 1: "red" },
        });
        heatLayer.addLayer(heat);
    }
}

// === REAL ESTATE DISPLAY ===
function displayRealEstate(data) {
    realEstateLayer.clearLayers();
    if (data.length === 0) return;

    const values = data.map(d => d.current_value).filter(v => v > 0);
    const minVal = Math.min(...values);
    const maxVal = Math.max(...values);

    data.forEach((re) => {
        if (!re.location) return;
        const [lng, lat] = re.location.coordinates;
        const color = getPriceColor(re.current_value, minVal, maxVal);

        const marker = L.circleMarker([lat, lng], {
            radius: 10,
            fillColor: color,
            color: "#555",
            weight: 1,
            fillOpacity: 0.65,
        });

        const yoy = re.yoy_change_pct !== null ? `${re.yoy_change_pct > 0 ? "+" : ""}${re.yoy_change_pct.toFixed(1)}%` : "N/A";
        marker.bindPopup(`
            <div style="min-width: 160px;">
                <strong>ZIP: ${re.zip_code}</strong><br>
                ${re.city ? `${re.city}, ${re.state}<br>` : ""}
                <hr style="margin: 4px 0;">
                Median Value: <strong>$${re.current_value.toLocaleString()}</strong><br>
                YoY Change: ${yoy}<br>
                ${re.metro ? `Metro: ${re.metro}` : ""}
            </div>
        `);
        realEstateLayer.addLayer(marker);
    });
}

// === OPPORTUNITY DISPLAY ===
function displayOpportunityZones(zones) {
    opportunityLayer.clearLayers();

    zones.forEach((zone) => {
        const [lng, lat] = zone.location.coordinates;

        const marker = L.circleMarker([lat, lng], {
            radius: Math.min(6 + zone.segment_count * 2, 20),
            fillColor: getOpportunityColor(zone.opportunity_score),
            color: "#333",
            weight: 1,
            opacity: 1,
            fillOpacity: 0.75,
        });

        marker.bindPopup(`
            <div style="min-width: 200px;">
                <strong>ZIP: ${zone.zip_code}</strong>
                ${zone.city ? `<br>${zone.city}, ${zone.state}` : ""}
                <hr style="margin: 6px 0;">
                <table style="width:100%; font-size: 13px;">
                    <tr><td>Opportunity</td><td><strong>${(zone.opportunity_score * 100).toFixed(1)}%</strong></td></tr>
                    <tr><td>Strava Score</td><td>${(zone.strava_score * 100).toFixed(1)}%</td></tr>
                    <tr><td>Affordability</td><td>${(zone.re_score * 100).toFixed(1)}%</td></tr>
                    <tr><td colspan="2"><hr style="margin: 4px 0;"></td></tr>
                    <tr><td>Segments</td><td>${zone.segment_count}</td></tr>
                    <tr><td>Total Efforts</td><td>${(zone.total_efforts || 0).toLocaleString()}</td></tr>
                    <tr><td>Athletes</td><td>${(zone.total_athletes || 0).toLocaleString()}</td></tr>
                    <tr><td>Home Value</td><td>$${(zone.median_home_value || 0).toLocaleString()}</td></tr>
                </table>
            </div>
        `);

        opportunityLayer.addLayer(marker);
    });
}
