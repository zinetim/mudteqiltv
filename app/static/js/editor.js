// Xəbər mətni redaktoru (Quill 2)
// - Qalın / əyri / altdan xətt / başlıq / siyahı
// - Şəkil: toolbar düyməsi, Ctrl+V yapışdırma və ya sürükləmə ilə mətnin içinə
(function () {
  const form = document.getElementById('article-form');
  const host = document.getElementById('editor');
  if (!form || !host || typeof Quill === 'undefined') return;

  const uploadUrl = host.dataset.uploadUrl;
  const csrf = form.querySelector('input[name="csrf_token"]').value;
  const bodyInput = document.getElementById('body-input');
  const initialBody = document.getElementById('body-initial').value;
  const fileInput = document.getElementById('inline-file');
  const statusEl = document.getElementById('upload-status');

  let pendingUploads = 0;
  let lastRange = null;

  const baseName = (name) => name.replace(/\.[^.]+$/, '');
  const setStatus = (msg) => { statusEl.textContent = msg; };

  const quill = new Quill(host, {
    theme: 'snow',
    placeholder: 'Xəbərin mətnini yazın…',
    modules: {
      toolbar: {
        container: [
          [{ header: [2, 3, 4, false] }],
          ['bold', 'italic', 'underline', 'strike'],
          [{ list: 'ordered' }, { list: 'bullet' }],
          ['blockquote', 'link', 'image'],
          [{ align: [] }],
          ['clean'],
        ],
        handlers: {
          image: () => fileInput.click(),
        },
      },
    },
  });

  // Mövcud xəbərin mətnini yüklə
  if (initialBody.trim()) {
    quill.clipboard.dangerouslyPasteHTML(initialBody, 'silent');
    quill.history.clear();
  }

  quill.on('selection-change', (range) => {
    if (range) lastRange = range;
  });

  async function uploadFile(file) {
    const fd = new FormData();
    fd.append('file', file);
    const res = await fetch(uploadUrl, {
      method: 'POST',
      body: fd,
      headers: { 'X-CSRFToken': csrf },
      credentials: 'same-origin',
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || 'Şəkil yüklənmədi.');
    return data;
  }

  async function insertImage(file, alt) {
    pendingUploads += 1;
    setStatus('Şəkil yüklənir…');
    try {
      const data = await uploadFile(file);
      const range = lastRange || { index: Math.max(quill.getLength() - 1, 0), length: 0 };
      if (range.length) quill.deleteText(range.index, range.length, 'user');

      quill.insertEmbed(range.index, 'image', data.url, 'user');
      quill.formatText(range.index, 1, 'alt', alt || '', 'user'); // SEO üçün alt mətn
      quill.insertText(range.index + 1, '\n', 'user');           // şəkildən sonra yeni abzas
      quill.setSelection(range.index + 2, 0, 'user');
      setStatus('Şəkil əlavə edildi ✓');
    } catch (err) {
      setStatus(err.message);
    } finally {
      pendingUploads -= 1;
    }
  }

  // Toolbar → şəkil faylı seçimi
  fileInput.addEventListener('change', () => {
    const file = fileInput.files && fileInput.files[0];
    fileInput.value = '';
    if (!file) return;
    const suggested = baseName(file.name);
    const alt = window.prompt('Şəkil üçün qısa təsvir (alt mətn — SEO üçün vacibdir):', suggested);
    insertImage(file, alt || suggested);
  });

  // Ctrl+V ilə şəkil yapışdırma (mətn yoxdursa)
  quill.root.addEventListener('paste', (e) => {
    const items = Array.from(e.clipboardData?.items || []);
    const hasText = items.some((i) => i.type === 'text/plain' || i.type === 'text/html');
    const files = items
      .filter((i) => i.kind === 'file' && i.type.startsWith('image/'))
      .map((i) => i.getAsFile())
      .filter(Boolean);
    if (!files.length || hasText) return;
    e.preventDefault();
    files.forEach((file) => insertImage(file, 'yapışdırılmış şəkil'));
  }, true);

  // Faylı sürükləyib buraxma
  quill.root.addEventListener('drop', (e) => {
    const files = Array.from(e.dataTransfer?.files || []).filter((f) => f.type.startsWith('image/'));
    if (!files.length) return;
    e.preventDefault();
    files.forEach((file) => insertImage(file, baseName(file.name)));
  }, true);

  // Yükləmə bitməmişsə formanı göndərmə
  form.addEventListener('submit', (e) => {
    if (pendingUploads > 0) {
      e.preventDefault();
      setStatus('Şəkillər hələ yüklənir, bir az gözləyin…');
      return;
    }
    bodyInput.value = quill.root.innerHTML;
  });
})();
