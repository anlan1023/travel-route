(function () {
    function escapeHtml(value) {
        return String(value || '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    function getValidStops(stops) {
        return (stops || []).filter((item) => {
            return Number(item.longitude) && Number(item.latitude);
        });
    }

    function renderPlannerRouteMap(stops) {
        const mapElement = document.getElementById('planner-map');
        const validStops = getValidStops(stops);

        if (!mapElement || !window.AMap || !validStops.length) {
            return;
        }

        mapElement.innerHTML = '';
        const map = new AMap.Map('planner-map', {
            zoom: 11,
            center: [Number(validStops[0].longitude), Number(validStops[0].latitude)],
            viewMode: '2D'
        });

        const markerList = [];
        const path = [];

        validStops.forEach((stop, index) => {
            const position = [Number(stop.longitude), Number(stop.latitude)];
            path.push(position);

            const marker = new AMap.Marker({
                position: position,
                title: stop.name,
                label: {
                    direction: 'top',
                    content: `<div class="map-marker-label-cartoon">${index + 1}</div>`
                }
            });

            const imageHtml = stop.image
                ? `<img class="map-info-image-cartoon" src="${escapeHtml(stop.image)}" alt="${escapeHtml(stop.name)}">`
                : '';
            const infoWindow = new AMap.InfoWindow({
                offset: new AMap.Pixel(0, -30),
                content: `<div class="map-info-cartoon">${imageHtml}<strong>${escapeHtml(stop.name)}</strong><p>${escapeHtml(stop.intro)}</p></div>`
            });

            marker.on('click', function () {
                infoWindow.open(map, marker.getPosition());
            });

            marker.setMap(map);
            markerList.push(marker);
        });

        if (path.length > 1) {
            const polyline = new AMap.Polyline({
                path: path,
                strokeColor: '#0f766e',
                strokeWeight: 6,
                strokeOpacity: 0.9,
                lineJoin: 'round'
            });
            polyline.setMap(map);
        }

        map.setFitView(markerList, false, [50, 50, 50, 50]);
    }

    function renderInitialRouteMap() {
        const dataElement = document.getElementById('route-stop-data');

        if (!dataElement) {
            return;
        }

        const stops = JSON.parse(dataElement.textContent || '[]');
        renderPlannerRouteMap(stops);
    }

    // 暴露给外部（如 SSE 流式接收时）调用
    window.renderPlannerRouteMap = renderPlannerRouteMap;

    // 页面加载时尝试渲染初始数据
    renderInitialRouteMap();
})();