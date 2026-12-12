document.querySelectorAll('[data-auth-form]').forEach((form) => {
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const message = form.querySelector('[data-form-message]');
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        message.textContent = 'Please wait...';

        try {
            const response = await fetch(form.dataset.apiUrl, {
                method: 'POST',
                body: new FormData(form),
                headers: { Accept: 'application/json' },
            });
            const data = await response.json();

            if (!response.ok) {
                message.textContent = Object.entries(data)
                    .map(([field, errors]) => `${field}: ${[].concat(errors).join(', ')}`)
                    .join(' ');
                return;
            }

            sessionStorage.setItem('jwtAccess', data.access);
            sessionStorage.setItem('jwtRefresh', data.refresh);
            window.location.assign('/shop/');
        } catch (error) {
            message.textContent = `Request failed: ${error.message}`;
        } finally {
            button.disabled = false;
        }
    });
});
