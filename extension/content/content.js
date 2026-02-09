/**
 * Content script для hh.ru: ищет кнопки "Откликнуться" и автоматически отправляет отклик с шаблоном.
 * Работает только при включённой настройке и при активной лицензии (проверяется в background).
 */

(function () {
  const DELAY_MS_KEY = 'delaySec';
  const MESSAGE_KEY = 'messageTemplate';
  const ENABLED_KEY = 'enabled';
  const LICENSE_ALLOWED_KEY = 'licenseAllowed';

  function getStorage(keys) {
    return new Promise(resolve => {
      chrome.storage.local.get(keys, resolve);
    });
  }

  function setStorage(obj) {
    return new Promise(resolve => {
      chrome.storage.local.set(obj, resolve);
    });
  }

  /**
   * Селекторы для кнопки отклика на hh.ru (могут меняться при обновлении сайта).
   * data-qa — атрибуты для тестов на hh.ru, часто стабильны.
   */
  const RESPONSE_BUTTON_SELECTORS = [
    '[data-qa="vacancy-serp__vacancy_response"]',
    '[data-qa="vacancy-response-link"]',
    'a[data-qa*="response"]',
    '.bloko-button[data-qa*="response"]',
    'a.bloko-button[data-qa*="vacancy_response"]'
  ];

  function findResponseButtons() {
    for (const sel of RESPONSE_BUTTON_SELECTORS) {
      const nodes = document.querySelectorAll(sel);
      if (nodes.length) return Array.from(nodes);
    }
    return [];
  }

  /**
   * Получить название вакансии и работодателя с карточки в списке (для подстановки в шаблон).
   */
  function getVacancyContext(card) {
    const root = card.closest('[data-qa="vacancy-serp__vacancy"]') || card.closest('div[class*="vacancy"]') || card;
    const nameEl = root.querySelector('[data-qa="vacancy-serp__vacancy-title"], a.bloko-link[href*="/vacancy/"]');
    const employerEl = root.querySelector('[data-qa="vacancy-serp__vacancy-employer"], a[data-qa*="employer"]');
    return {
      vacancy_name: nameEl ? nameEl.textContent.trim() : 'Вакансия',
      employer_name: employerEl ? employerEl.textContent.trim() : 'Компания'
    };
  }

  function fillTemplate(template, context) {
    let out = template;
    for (const [key, value] of Object.entries(context)) {
      out = out.replace(new RegExp('{{' + key + '}}', 'g'), value || '');
    }
    return out;
  }

  /**
   * Найти текстовое поле для сопроводительного письма в модалке/форме отклика.
   */
  function findMessageTextarea() {
    const selectors = [
      '[data-qa="vacancy-response-popup-form-letter-input"]',
      'textarea[name*="letter"]',
      'textarea[placeholder*="письм"]',
      'textarea[placeholder*="сопроводительн"]',
      '.bloko-textarea'
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el && el.offsetParent !== null) return el;
    }
    return null;
  }

  /**
   * Клик по кнопке отклика, затем заполнение письма и отправка (если модалка открылась).
   */
  async function clickAndFill(button, messageText) {
    button.click();
    await new Promise(r => setTimeout(r, 800));
    const textarea = findMessageTextarea();
    if (textarea) {
      textarea.focus();
      textarea.value = messageText;
      textarea.dispatchEvent(new Event('input', { bubbles: true }));
      await new Promise(r => setTimeout(r, 300));
      const submitBtn = document.querySelector('[data-qa="vacancy-response-popup-form-submit"], button[type="submit"], [data-qa*="submit"]');
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.click();
        return true;
      }
    }
    return false;
  }

  async function runOnce() {
    const { enabled, licenseAllowed, messageTemplate, delaySec } = await getStorage([ENABLED_KEY, LICENSE_ALLOWED_KEY, MESSAGE_KEY, DELAY_MS_KEY]);
    // Если лицензия ещё не проверена — разрешаем (background обновит при проверке)
    if (!enabled || licenseAllowed === false) return;

    const template = messageTemplate || 'Добрый день! Меня заинтересовала вакансия {{vacancy_name}}. С уважением.';
    const delayMs = (delaySec || 3) * 1000;

    const buttons = findResponseButtons();
    for (const btn of buttons) {
      if (btn.disabled || btn.getAttribute('data-processed') === 'yes') continue;
      const card = btn.closest('[data-qa="vacancy-serp__vacancy"]') || btn.closest('div[class*="vacancy"]');
      const context = getVacancyContext(btn);
      const message = fillTemplate(template, context);
      btn.setAttribute('data-processed', 'yes');
      const sent = await clickAndFill(btn, message);
      if (sent) await new Promise(r => setTimeout(r, delayMs));
      else await new Promise(r => setTimeout(r, 500));
    }
  }

  // Периодический запуск на странице поиска вакансий
  const url = window.location.href;
  if (/hh\.ru\/vacancies|hh\.ru\/search\/vacancy/.test(url)) {
    const interval = setInterval(runOnce, 4000);
    runOnce();
    // Остановить при уходе со страницы (при SPA — наблюдатель за сменой контента можно добавить)
    window.addEventListener('unload', () => clearInterval(interval));
  }
})();
