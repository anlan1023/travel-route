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

        const path = [];

        validStops.forEach((stop, index) => {
            const position = [Number(stop.longitude), Number(stop.latitude)];
            path.push(position);

            const marker = new AMap.Marker({
                position: position,
                title: stop.name,
                content: `<div class="map-marker-pin-cartoon">${index + 1}</div>`,
                anchor: 'center'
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
        });

        if (path.length > 1) {
            const polyline = new AMap.Polyline({
                path: path,
                strokeColor: '#0e6b61',
                strokeWeight: 6,
                strokeOpacity: 0.9,
                lineJoin: 'round'
            });
            polyline.setMap(map);
        }

        const longitudes = validStops.map((stop) => Number(stop.longitude));
        const latitudes = validStops.map((stop) => Number(stop.latitude));
        const minLongitude = Math.min(...longitudes);
        const maxLongitude = Math.max(...longitudes);
        const minLatitude = Math.min(...latitudes);
        const maxLatitude = Math.max(...latitudes);
        const span = Math.max(maxLongitude - minLongitude, maxLatitude - minLatitude);
        let zoom = 13;

        if (span > 2) {
            zoom = 7;
        } else if (span > 1) {
            zoom = 8;
        } else if (span > 0.5) {
            zoom = 9;
        } else if (span > 0.25) {
            zoom = 10;
        } else if (span > 0.1) {
            zoom = 11;
        } else if (span > 0.04) {
            zoom = 12;
        }

        map.setZoomAndCenter(zoom, [
            (minLongitude + maxLongitude) / 2,
            (minLatitude + maxLatitude) / 2
        ]);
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
