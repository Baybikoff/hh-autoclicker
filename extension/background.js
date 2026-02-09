/**
 * Service Worker: проверка лицензии при старте и при открытии popup.
 * Сохраняет результат в storage для content script.
 */
importScripts('config.js');
const BACKEND_URL = (typeof HH_AUTOCLICKER_CONFIG !== 'undefined' && HH_AUTOCLICKER_CONFIG.BACKEND_URL) || 'https://your-backend.example.com';
const LICENSE_CHECK_INTERVAL_MS = 60 * 60 * 1000; // 1 раз в час

async function getExtensionId() {
  const { extensionId } = await chrome.storage.local.get('extensionId');
  if (extensionId) return extensionId;
  const id = 'ext_' + Math.random().toString(36).slice(2) + Date.now().toString(36);
  await chrome.storage.local.set({ extensionId: id });
  return id;
}

async function checkLicense() {
  try {
    const extId = await getExtensionId();
    const res = await fetch(`${BACKEND_URL}/api/license/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ extension_id: extId })
    });
    const data = await res.json();
    await chrome.storage.local.set({
      licenseAllowed: !!data.allowed,
      licenseCheckedAt: Date.now()
    });
    return data.allowed;
  } catch (e) {
    console.warn('HH Autoclicker: license check failed', e);
    await chrome.storage.local.set({ licenseAllowed: false, licenseCheckedAt: Date.now() });
    return false;
  }
}

chrome.runtime.onInstalled.addListener(async () => {
  await checkLicense();
});

chrome.runtime.onStartup.addListener(async () => {
  const { licenseCheckedAt } = await chrome.storage.local.get('licenseCheckedAt');
  if (!licenseCheckedAt || Date.now() - licenseCheckedAt > LICENSE_CHECK_INTERVAL_MS) {
    await checkLicense();
  }
});

// При открытии popup обновляем лицензию
chrome.action.onClicked.addListener(async () => {
  await checkLicense();
});
