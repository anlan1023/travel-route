import { spawn } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const chromePath = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const debugPort = 9334;
const root = path.dirname(fileURLToPath(import.meta.url));
const baseUrl = "http://127.0.0.1:8001";
const adminSessionId = process.env.APP_ADMIN_SESSION || "";
const planOwnerSessionId = process.env.APP_PLAN_SESSION || "";
const profileDir = path.join(os.tmpdir(), `codex-app-review-${Date.now()}`);

const pageDefinitions = [
    { name: "login", url: "/login/", auth: false },
    { name: "register", url: "/register/", auth: false },
    { name: "home", url: "/", auth: true },
    { name: "attractions", url: "/travelattraction", auth: true },
    { name: "guides", url: "/guides", auth: true },
    { name: "planner", url: "/planner", auth: true },
    { name: "plan-detail", url: "/plannerplan/1/", auth: true, session: "plan-owner" },
    { name: "plan-detail-results", url: "/plannerplan/1/", auth: true, session: "plan-owner", scrollY: 680 },
    { name: "plan-success-results", url: "/plannerplan/9/", auth: true, session: "plan-owner", scrollY: 680 },
    { name: "attraction-detail", url: "/travelattraction/31677717/", auth: true },
    { name: "guide-detail", url: "/guides1/", auth: true },
    { name: "guide-create", url: "/guidescreate/", auth: true },
    { name: "profile", url: "/profile/", auth: true },
];

const pageFilter = process.env.CAPTURE_PAGE;
const pages = pageFilter
    ? pageDefinitions.filter((page) => page.name === pageFilter)
    : pageDefinitions;

const viewports = [
    { name: "desktop", width: 1440, height: 900 },
    { name: "mobile", width: 390, height: 844 },
];

const delay = (milliseconds) => new Promise((resolve) => {
    setTimeout(resolve, milliseconds);
});

await mkdir(root, { recursive: true });

const chrome = spawn(chromePath, [
    "--headless=new",
    "--no-sandbox",
    "--disable-gpu",
    "--enable-unsafe-swiftshader",
    "--use-angle=swiftshader",
    "--hide-scrollbars",
    "--no-first-run",
    "--disable-extensions",
    `--remote-debugging-port=${debugPort}`,
    `--user-data-dir=${profileDir}`,
    "about:blank",
], {
    stdio: "ignore",
});

const getDebugInfo = async () => {
    for (let attempt = 0; attempt < 60; attempt += 1) {
        try {
            const response = await fetch(`http://127.0.0.1:${debugPort}/json/version`);
            if (response.ok) {
                return response.json();
            }
        } catch {
            // Chrome is still starting.
        }
        await delay(100);
    }
    throw new Error("Chrome DevTools endpoint did not start.");
};

const debugInfo = await getDebugInfo();
const socket = new WebSocket(debugInfo.webSocketDebuggerUrl);
const pending = new Map();
const exceptions = [];
let nextId = 1;

await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, { once: true });
    socket.addEventListener("error", reject, { once: true });
});

socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.method === "Runtime.exceptionThrown") {
        exceptions.push(message.params.exceptionDetails?.text || "Unknown runtime exception");
        return;
    }
    if (!message.id || !pending.has(message.id)) {
        return;
    }
    const { resolve, reject } = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) {
        reject(new Error(message.error.message));
        return;
    }
    resolve(message.result);
});

const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const id = nextId;
    nextId += 1;
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params, sessionId }));
});

const waitForImages = async (sessionId) => {
    await send("Runtime.evaluate", {
        expression: `Promise.all(Array.from(document.images).map((image) => {
            if (image.complete) return Promise.resolve();
            return new Promise((resolve) => {
                image.addEventListener("load", resolve, { once: true });
                image.addEventListener("error", resolve, { once: true });
            });
        }))`,
        awaitPromise: true,
    }, sessionId);
};

const results = [];
try {
    for (const pageSpec of pages) {
        for (const viewport of viewports) {
            const { targetId } = await send("Target.createTarget", { url: "about:blank" });
            const { sessionId } = await send("Target.attachToTarget", {
                targetId,
                flatten: true,
            });

            await send("Page.enable", {}, sessionId);
            await send("Runtime.enable", {}, sessionId);
            await send("Network.enable", {}, sessionId);
            await send("Emulation.setDeviceMetricsOverride", {
                width: viewport.width,
                height: viewport.height,
                deviceScaleFactor: 1,
                mobile: viewport.name === "mobile",
                screenWidth: viewport.width,
                screenHeight: viewport.height,
            }, sessionId);

            if (pageSpec.auth) {
                const cookieValue = pageSpec.session === "plan-owner"
                    ? planOwnerSessionId
                    : adminSessionId;
                if (!cookieValue) {
                    throw new Error(
                        pageSpec.session === "plan-owner"
                            ? "Set APP_PLAN_SESSION before capturing plan detail pages."
                            : "Set APP_ADMIN_SESSION before capturing authenticated pages."
                    );
                }
                await send("Network.setCookie", {
                    name: "sessionid",
                    value: cookieValue,
                    url: baseUrl,
                    path: "/",
                    httpOnly: true,
                    sameSite: "Lax",
                }, sessionId);
            }

            const url = `${baseUrl}${pageSpec.url}`;
            await send("Page.navigate", { url }, sessionId);
            await delay(500);
            await waitForImages(sessionId);
            await delay(300);

            if (pageSpec.url.startsWith("/plannerplan")) {
                await delay(1200);
            }

            if (pageSpec.scrollY) {
                await send("Runtime.evaluate", {
                    expression: `window.scrollTo(0, ${pageSpec.scrollY})`,
                }, sessionId);
                await delay(200);
            }

            const metrics = await send("Runtime.evaluate", {
                expression: `({
                    title: document.title,
                    innerWidth: window.innerWidth,
                    innerHeight: window.innerHeight,
                    scrollWidth: document.documentElement.scrollWidth,
                    bodyScrollWidth: document.body.scrollWidth,
                    imageCount: document.images.length,
                    brokenImages: Array.from(document.images).filter((image) => !image.complete || image.naturalWidth === 0).length
                })`,
                returnByValue: true,
            }, sessionId);

            if (metrics.exceptionDetails) {
                throw new Error(metrics.exceptionDetails.text);
            }

            const screenshot = await send("Page.captureScreenshot", {
                format: "png",
                captureBeyondViewport: false,
                fromSurface: true,
            }, sessionId);

            const fileName = `${pageSpec.name}-${viewport.name}.png`;
            await writeFile(path.join(root, fileName), Buffer.from(screenshot.data, "base64"));
            results.push({
                file: fileName,
                url: pageSpec.url,
                viewport: `${viewport.width}x${viewport.height}`,
                ...metrics.result.value,
            });

            await send("Target.closeTarget", { targetId });
        }
    }
} finally {
    socket.close();
    chrome.kill();
}

console.log(JSON.stringify({ exceptions, results }, null, 2));
