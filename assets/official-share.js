(() => {
  'use strict';

  const section = document.querySelector('[data-official-share]');
  if (!section) return;

  const status = section.querySelector('[data-copy-status]');
  if (!status) return;

  section.querySelectorAll('[data-copy-target]').forEach((button) => {
    const field = document.getElementById(button.dataset.copyTarget);
    if (!field || !section.contains(field)) return;

    button.hidden = false;
    button.addEventListener('click', async () => {
      button.disabled = true;
      status.textContent = '';

      try {
        if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
          throw new Error('Clipboard unavailable');
        }

        await navigator.clipboard.writeText(field.value);
        status.textContent = `${button.dataset.copyLabel} 복사가 완료되었습니다.`;
      } catch {
        field.focus();
        field.select();
        field.setSelectionRange(0, field.value.length);
        status.textContent = '자동 복사가 지원되지 않거나 허용되지 않았습니다. 선택된 내용을 직접 복사해 주세요.';
      } finally {
        button.disabled = false;
      }
    });
  });
})();

// Keep the profile link usable when sharing and clipboard APIs are unavailable.
(() => {
  'use strict';
  const row = document.querySelector('.naver-link');
  if (!row) return;
  const link = row.querySelector('a');
  const button = row.querySelector('button');
  const field = row.querySelector('input');
  const status = row.querySelector('[role=status]');
  const url = link.href;
  if (!navigator.share) button.textContent = '주소 복사';
  button.hidden = false;
  button.addEventListener('click', async () => {
    field.hidden = true;
    status.textContent = '';
    button.disabled = true;
    try {
      if (navigator.share) {
        try {
          await navigator.share({
            title: '소설가 이후(李後) 네이버 인물정보',
            text: '《연》·《데자뷔》·《소나기》를 쓴 소설가 이후(李後)의 네이버 인물정보입니다.',
            url
          });
          return;
        } catch (error) {
          if (error.name === 'AbortError') return;
        }
      }
      await navigator.clipboard.writeText(url);
      status.textContent = '네이버 인물정보 주소를 복사했습니다.';
    } catch {
      field.value = url;
      field.hidden = false;
      field.focus();
      field.select();
      status.textContent = '선택된 주소를 복사해 주세요.';
    } finally {
      button.disabled = false;
    }
  });
})();
