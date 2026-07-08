function updateFileName(fieldId) {
  const input = document.getElementById(fieldId);
  const nameEl = document.getElementById(fieldId + '_name');
  if (input && input.files.length > 0) {
    nameEl.textContent = input.files[0].name;
    nameEl.style.color = '#1f2937';
  }
}

const uploadForm = document.getElementById('uploadForm');
if (uploadForm) {
  uploadForm.addEventListener('submit', function (e) {
    const fields = ['tenth_file', 'twelfth_file', 'degree_file'];
    const labels  = ['10th', '12th', 'Degree'];

    for (let i = 0; i < fields.length; i++) {
      const file = document.getElementById(fields[i]);
      if (!file || !file.files.length) {
        alert('Please upload a file for ' + labels[i]);
        e.preventDefault();
        return;
      }
    }

    const btn     = document.getElementById('submitBtn');
    const btnText = document.getElementById('btnText');
    const spinner = document.getElementById('spinner');
    if (btn && btnText && spinner) {
      btnText.textContent = 'Processing...';
      spinner.classList.remove('hidden');
      btn.disabled = true;
    }
  });
}
