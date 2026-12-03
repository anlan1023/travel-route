(function () {
    const form = document.getElementById('planner-form');
    const submitButton = document.getElementById('planner-submit');
    const stepList = document.getElementById('planner-step-list');
    const formErrors = document.getElementById('planner-form-errors');
    const errorText = document.getElementById('planner-error-text');
    const finalText = document.getElementById('planner-final-text');
    const stopGrid = document.getElementById('planner-stop-grid');
    const mapElement = document.getElementById('planner-map');
    const historyModal = document.getElementById('planner-history-modal');
    const historyList = document.getElementById('planner-history-list');
    const initialFinalPlanElement = document.getElementById('initial-final-plan');

    const markdownRenderer = window.markdownit ? window.markdownit({
        html: false,
        linkify: true,
        breaks: true
    }) : null;

    let finalMarkdownSource = '';

    if (!form) {
        return;
    }

    // 1. 工具函数：防止 XSS 攻击
    function escapeHtml(value) {
        return String(value || '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }

    // 2. UI 状态控制
    function setPlanningState(isPlanning) {
        if (!submitButton) {
            return;
        }
        submitButton.disabled = isPlanning;
        submitButton.textContent = isPlanning ? '规划中...' : '开始规划';
    }

    function resetPlannerPanels() {
        if (formErrors) {
            formErrors.innerHTML = '';
            formErrors.classList.add('is-hidden');
        }
        if (stepList) {
            stepList.innerHTML = '';
        }
        if (errorText) {
            errorText.textContent = '';
            errorText.classList.add('is-hidden');
        }
        if (finalText) {
            finalMarkdownSource = '';
            finalText.textContent = '正在等待 AI 输出路线结果...';
            finalText.classList.add('is-empty');
        }
        if (stopGrid) {
            stopGrid.innerHTML = '';
            stopGrid.classList.add('is-hidden');
        }
        if (mapElement) {
            mapElement.innerHTML = '<div id="planner-map-placeholder" class="planner-map-placeholder-cartoon"><strong>等待路线点位</strong><span>AI 生成景点顺序后会自动标点并连线。</span></div>';
        }
    }

    // 3. 错误提示
    function showFormErrors(errors) {
        if (!formErrors) {
            return;
        }
        formErrors.innerHTML = (errors || []).map((error) => {
            return `<p class="message-item-cartoon error">${escapeHtml(error)}</p>`;
        }).join('');
        formErrors.classList.remove('is-hidden');
    }

    function showRuntimeError(message) {
        if (!errorText) {
            return;
        }
        errorText.textContent = message || 'AI 路线规划失败，请稍后再试。';
        errorText.classList.remove('is-hidden');
    }

    // 4. 过程步骤渲染
    function appendStep(step) {
        if (!stepList) {
            return;
        }
        const index = stepList.querySelectorAll('.planner-step-cartoon').length + 1;
        const status = step.status || 'success';
        const html = [
            `<div class="planner-step-cartoon ${escapeHtml(status)}">`,
            `<span>${index}</span>`,
            `<div>`,
            `<strong>${escapeHtml(step.title)}</strong>`,
            `<p>${escapeHtml(step.description)}</p>`,
            `</div>`,
            `</div>`
        ].join('');
        stepList.insertAdjacentHTML('beforeend', html);
        stepList.scrollTop = stepList.scrollHeight;
    }

    // 5. 最终结果渲染
    function startFinalOutput() {
        if (!finalText) {
            return;
        }
        finalMarkdownSource = '';
        renderMarkdownResult('');
        finalText.classList.remove('is-empty');
    }

    function appendFinalOutput(content) {
        if (!finalText) {
            return;
        }
        if (finalText.classList.contains('is-empty')) {
            startFinalOutput();
        }
        finalMarkdownSource += content || '';
        renderMarkdownResult(finalMarkdownSource);
        finalText.scrollTop = finalText.scrollHeight;
    }

    function renderMarkdownResult(markdownText) {
        if (!finalText) {
            return;
        }
        if (!markdownText) {
            finalText.innerHTML = '';
            return;
        }
        if (markdownRenderer) {
            finalText.innerHTML = markdownRenderer.render(markdownText);
        } else {
            finalText.textContent = markdownText;
        }
    }

    // 6. 行程卡片渲染
    function renderStops(stops) {
        if (!stopGrid || !stops || !stops.length) {
            return;
        }
        stopGrid.innerHTML = stops.map((stop) => {
            return [
                '<article class="planner-stop-card-cartoon">',
                `<span>第 ${escapeHtml(stop.day_index)} 天 · 第 ${escapeHtml(stop.sequence)} 站</span>`,
                `<h3>${escapeHtml(stop.name)}</h3>`,
                `<p>${escapeHtml(stop.intro)}</p>`,
                `<strong>${escapeHtml(stop.longitude)}, ${escapeHtml(stop.latitude)}</strong>`,
                '</article>'
            ].join('');
        }).join('');
        stopGrid.classList.remove('is-hidden');
    }

    // 7. 地图渲染 (调用外部地图插件)
    function renderMap(stops) {
        if (window.renderPlannerRouteMap) {
            window.renderPlannerRouteMap(stops || []);
        }
    }

    // 8. 历史记录添加
    function addHistoryItem(payload) {
        if (!historyList || !payload.plan_id) {
            return;
        }
        const formData = new FormData(form);
        const city = formData.get('city') || '';
        const travelTime = formData.get('travel_time') || '';
        const detailUrl = `${form.dataset.detailPrefix || '/planner/'}${payload.plan_id}/`;

        const emptyItem = historyList.querySelector('.empty-comment-cartoon');
        if (emptyItem) {
            emptyItem.remove();
        }

        historyList.insertAdjacentHTML('afterbegin', [
            `<a href="${escapeHtml(detailUrl)}" class="planner-history-item-cartoon">`,
            `<strong>${escapeHtml(city)} · ${escapeHtml(travelTime)}</strong>`,
            `<span>刚刚 · 规划成功</span>`,
            `</a>`
        ].join(''));

        window.history.replaceState({ data: {} }, '', detailUrl);
    }

    // 9. SSE 事件处理分发
    function handleStreamEvent(eventName, payload) {
        if (eventName === 'validation_error') {
            showFormErrors(payload.errors || []);
            setPlanningState(false);
            return;
        }
        if (eventName === 'step') {
            appendStep(payload);
            return;
        }
        if (eventName === 'route_stops') {
            renderStops(payload.route_stops || []);
            renderMap(payload.route_stops || []);
            return;
        }
        if (eventName === 'final_start') {
            startFinalOutput();
            return;
        }
        if (eventName === 'final_delta') {
            appendFinalOutput(payload.content || '');
            return;
        }
        if (eventName === 'done') {
            if (payload.final_plan && finalText && !finalMarkdownSource.trim()) {
                finalMarkdownSource = payload.final_plan;
                renderMarkdownResult(finalMarkdownSource);
            }
            if (payload.map_stops) {
                renderMap(payload.map_stops || []);
            }
            addHistoryItem(payload);
            setPlanningState(false);
            return;
        }
        if (eventName === 'error') {
            showRuntimeError(payload.message);
            setPlanningState(false);
        }
    }

    // 10. SSE 数据块解析
    function parseSseBlock(block) {
        const lines = block.split(/\r?\n/);
        let eventName = 'message';
        const dataLines = [];

        lines.forEach((line) => {
            if (line.startsWith('event:')) {
                eventName = line.slice(6).trim();
            }
            if (line.startsWith('data:')) {
                dataLines.push(line.slice(5).trimStart());
            }
        });

        if (!dataLines.length) {
            return null;
        }

        try {
            const payload = JSON.parse(dataLines.join('\n'));
            return { eventName, payload };
        } catch (e) {
            console.error("SSE Parse Error:", e);
            return null;
        }
    }

    // 11. 读取流数据
    async function readPlannerStream(response) {
        const reader = response.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buffer = '';

        while (true) {
            const result = await reader.read();
            buffer += decoder.decode(result.value || new Uint8Array(), { stream: !result.done });

            const blocks = buffer.split('\n\n');
            buffer = blocks.pop() || '';

            blocks.forEach((block) => {
                const parsed = parseSseBlock(block);
                if (parsed) {
                    handleStreamEvent(parsed.eventName, parsed.payload);
                }
            });

            if (result.done) {
                break;
            }
        }
    }

    // 12. 表单提交拦截与 Fetch 请求 (这里补全了原图缺失的 fetch 请求部分)
    async function submitPlannerForm(event) {
        event.preventDefault(); // 阻止表单默认提交

        if (!window.ReadableStream || !form.dataset.streamUrl) {
            return;
        }

        resetPlannerPanels();
        setPlanningState(true);

        try {
            const formData = new FormData(form);
            // 获取 CSRF Token
            const csrfToken = form.querySelector('[name=csrfmiddlewaretoken]')?.value;

            const response = await fetch(form.dataset.streamUrl, {
                method: 'POST',
                body: formData,
                headers: {
                    'X-CSRFToken': csrfToken
                }
            });

            if (!response.ok) {
                throw new Error('网络请求失败，请稍后再试。');
            }

            await readPlannerStream(response);
        } catch (error) {
            showRuntimeError(error.message);
            setPlanningState(false);
        }
    }

    // 13. 历史记录弹窗绑定
    function bindHistoryModal() {
        document.querySelectorAll('[data-history-open]').forEach((button) => {
            button.addEventListener('click', function () {
                if(historyModal) historyModal.hidden = false;
            });
        });

        document.querySelectorAll('[data-history-close]').forEach((button) => {
            button.addEventListener('click', function () {
                if(historyModal) historyModal.hidden = true;
            });
        });
    }

    // 14. 初始 Markdown 渲染 (回显已有的规划结果)
    function renderInitialMarkdownResult() {
        if (!initialFinalPlanElement || !finalText) {
            return;
        }

        try {
            const initialText = JSON.parse(initialFinalPlanElement.textContent || '""');
            if (!initialText) {
                return;
            }
            finalMarkdownSource = initialText;
            finalText.classList.remove('is-empty');
            renderMarkdownResult(finalMarkdownSource);
        } catch (e) {
            console.error("Initial markdown parse error", e);
        }
    }

    // --- 初始化绑定 ---
    form.addEventListener('submit', submitPlannerForm);
    renderInitialMarkdownResult();

    if (historyModal) {
        bindHistoryModal();
    }
})();