const DEFAULT_TEMPLATE = `Добрый день!
Меня заинтересовала вакансия {{vacancy_name}} в компании {{employer_name}}.
Прошу рассмотреть мою кандидатуру. Готов обсудить детали на собеседовании.
С уважением.`;

const BACKEND_URL = (typeof HH_AUTOCLICKER_CONFIG !== 'undefined' && HH_AUTOCLICKER_CONFIG.BACKEND_URL) || 'https://your-backend.example.com';

document.addEventListener('DOMContentLoaded', async () => {
  const licenseStatus = document.getElementById('licenseStatus');
  const trialInfo = document.getElementById('trialInfo');
  const paidInfo = document.getElementById('paidInfo');
  const userCodeEl = document.getElementById('userCode');
  const enabled = document.getElementById('enabled');
  const messageTemplate = document.getElementById('messageTemplate');
  const delaySec = document.getElementById('delaySec');
  const saveBtn = document.getElementById('saveSettings');
  const telegramLink = document.getElementById('telegramLink');

  // Загрузить настройки
  const { extensionId, enabled: en, messageTemplate: tmpl, delaySec: d } = await chrome.storage.local.get(['extensionId', 'enabled', 'messageTemplate', 'delaySec']);
  if (en !== undefined) enabled.checked = en;
  messageTemplate.value = tmpl || DEFAULT_TEMPLATE;
  if (d !== undefined) delaySec.value = d;

  // Получить или создать ID расширения (для лицензии)
  let extId = extensionId;
  if (!extId) {
    extId = 'ext_' + Math.random().toString(36).slice(2) + Date.now().toString(36);
    await chrome.storage.local.set({ extensionId: extId });
  }
  userCodeEl.textContent = extId;

  // Проверка лицензии
  try {
    const res = await fetch(`${BACKEND_URL}/api/license/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ extension_id: extId })
    });
    const data = await res.json();
    if (data.allowed) {
      licenseStatus.textContent = 'Доступ активен';
      licenseStatus.className = 'status active';
      if (data.trial_until) {
        trialInfo.textContent = `Пробный период до: ${new Date(data.trial_until).toLocaleDateString()}`;
        trialInfo.style.display = 'block';
      }
      if (data.paid_until) {
        paidInfo.textContent = `Оплачено до: ${new Date(data.paid_until).toLocaleDateString()}`;
        paidInfo.style.display = 'block';
      }
    } else {
      licenseStatus.textContent = 'Доступ закрыт. Оплатите подписку в боте.';
      licenseStatus.className = 'status expired';
      paidInfo.style.display = 'none';
      trialInfo.style.display = 'none';
    }
  } catch (e) {
    licenseStatus.textContent = 'Не удалось проверить лицензию. Проверьте интернет.';
    licenseStatus.className = 'status expired';
  }

  // Ссылка на бота
  const botUrl = (typeof HH_AUTOCLICKER_CONFIG !== 'undefined' && HH_AUTOCLICKER_CONFIG.TELEGRAM_BOT) || 'https://t.me/YourHHAutoclickerBot';
  telegramLink.href = botUrl;
  telegramLink.textContent = botUrl.replace('https://t.me/', '@');

  saveBtn.addEventListener('click', async () => {
    await chrome.storage.local.set({
      enabled: enabled.checked,
      messageTemplate: messageTemplate.value || DEFAULT_TEMPLATE,
      delaySec: Math.max(2, Math.min(60, parseInt(delaySec.value, 10) || 3))
    });
    saveBtn.textContent = 'Сохранено';
    setTimeout(() => { saveBtn.textContent = 'Сохранить'; }, 1500);
  });
});
