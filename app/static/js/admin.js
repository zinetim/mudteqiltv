// Admin paneli üçün ümumi skriptlər
document.addEventListener('DOMContentLoaded', () => {
  // Mobil menyu
  const menuBtn = document.querySelector('.menu-btn');
  const sidebar = document.getElementById('sidebar');
  if (menuBtn && sidebar) {
    menuBtn.addEventListener('click', () => sidebar.classList.toggle('open'));
  }

  // SEO sahələri üçün simvol sayğacı (data-count="160")
  document.querySelectorAll('[data-count]').forEach((input) => {
    const max = Number(input.dataset.count);
    const counter = input.closest('label')?.querySelector('em.count');
    const update = () => {
      if (counter) counter.textContent = `${input.value.length}/${max}`;
    };
    input.addEventListener('input', update);
    update();
  });

  // Başlıq şəkli seçiləndə dərhal önizləmə
  const coverInput = document.getElementById('cover-input');
  const coverPreview = document.getElementById('cover-preview');
  if (coverInput && coverPreview) {
    coverInput.addEventListener('change', () => {
      const file = coverInput.files[0];
      if (!file) return;
      coverPreview.src = URL.createObjectURL(file);
      coverPreview.hidden = false;
    });
  }
});
