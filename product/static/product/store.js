window.smartCart = (() => {
    let refreshPromise = null;

    function clearSession() {
        sessionStorage.removeItem('jwtAccess');
        sessionStorage.removeItem('jwtRefresh');
        window.location.replace('/login/');
    }

    function getErrorMessage(data, statusCode) {
        const detail = Object.entries(data)
            .map(([field, errors]) => `${field}: ${[].concat(errors).join(', ')}`)
            .join(' ');
        return detail || `Request failed (${statusCode}).`;
    }

    async function refreshAccessToken() {
        const refreshToken = sessionStorage.getItem('jwtRefresh');
        if (!refreshToken) {
            clearSession();
            throw new Error('Your session expired. Please sign in again.');
        }

        if (!refreshPromise) {
            refreshPromise = (async () => {
                const response = await fetch('/api/users/token/refresh/', {
                    method: 'POST',
                    headers: {
                        Accept: 'application/json',
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ refresh: refreshToken }),
                });
                let data;
                try {
                    data = await response.json();
                } catch {
                    if (response.status === 400 || response.status === 401) {
                        clearSession();
                    }
                    throw new Error(
                        `The server returned an invalid refresh response (${response.status}).`,
                    );
                }

                if (!response.ok) {
                    if (response.status === 400 || response.status === 401) {
                        clearSession();
                    }
                    throw new Error(getErrorMessage(data, response.status));
                }
                if (!data.access) {
                    clearSession();
                    throw new Error('The server did not return a refreshed access token.');
                }

                sessionStorage.setItem('jwtAccess', data.access);
                if (data.refresh) {
                    sessionStorage.setItem('jwtRefresh', data.refresh);
                }
                return data.access;
            })().finally(() => {
                refreshPromise = null;
            });
        }

        return refreshPromise;
    }

    function requireAuth() {
        if (
            !sessionStorage.getItem('jwtAccess')
            && !sessionStorage.getItem('jwtRefresh')
        ) {
            window.location.replace('/login/');
            return false;
        }
        return true;
    }

    async function apiRequest(url, options = {}) {
        const makeRequest = (token) => fetch(url, {
            ...options,
            headers: {
                Accept: 'application/json',
                ...options.headers,
                ...(token ? { Authorization: `Bearer ${token}` } : {}),
            },
        });

        let accessToken = sessionStorage.getItem('jwtAccess');
        if (!accessToken && sessionStorage.getItem('jwtRefresh')) {
            accessToken = await refreshAccessToken();
        }

        let response = await makeRequest(accessToken);
        if (response.status === 401 && sessionStorage.getItem('jwtRefresh')) {
            accessToken = await refreshAccessToken();
            response = await makeRequest(accessToken);
        }

        if (response.status === 204) {
            return null;
        }

        let data;
        try {
            data = await response.json();
        } catch (error) {
            throw new Error(`The server returned an invalid response (${response.status}).`);
        }

        if (!response.ok) {
            if (response.status === 401) {
                clearSession();
            }
            throw new Error(getErrorMessage(data, response.status));
        }

        return data;
    }

    async function initializeHeader() {
        const user = await apiRequest('/api/users/me/');
        document.querySelector('[data-account-name]').textContent = user.name || user.username;
        document.querySelector('[data-account-phone]').textContent =
            user.phone_number || 'Phone not provided';
        document.querySelector('[data-account-role]').textContent = user.role;
        document.querySelector('[data-orders-link]').hidden = user.role !== 'buyer';
        document.querySelector('[data-cart-link]').hidden = user.role !== 'buyer';
        document.querySelector('[data-wishlist-link]').hidden = user.role !== 'buyer';
        document.querySelector('[data-logout]').addEventListener('click', logout);
        return user;
    }

    function requestShippingAddress() {
        const dialog = document.querySelector('[data-shipping-address-dialog]');
        const form = dialog && dialog.querySelector('[data-shipping-address-form]');
        const addressInput = form && form.querySelector('[name="shipping_address"]');
        const cancelButton = dialog && dialog.querySelector('[data-shipping-address-cancel]');
        if (!dialog || !form || !addressInput || !cancelButton) {
            return Promise.reject(new Error('The delivery address form is unavailable.'));
        }

        return new Promise((resolve) => {
            let completed = false;
            const finish = (address) => {
                if (completed) {
                    return;
                }
                completed = true;
                form.removeEventListener('submit', submitAddress);
                cancelButton.removeEventListener('click', cancelAddress);
                dialog.removeEventListener('close', closeDialog);
                resolve(address);
            };
            const submitAddress = (event) => {
                event.preventDefault();
                if (!form.reportValidity()) {
                    return;
                }

                const address = addressInput.value.trim();
                if (!address) {
                    addressInput.setCustomValidity('Enter a delivery address.');
                    addressInput.reportValidity();
                    addressInput.setCustomValidity('');
                    return;
                }
                finish(address);
                dialog.close();
            };
            const cancelAddress = () => dialog.close();
            const closeDialog = () => finish(null);

            addressInput.value = '';
            form.addEventListener('submit', submitAddress);
            cancelButton.addEventListener('click', cancelAddress);
            dialog.addEventListener('close', closeDialog);
            dialog.showModal();
        });
    }

    function openRazorpayCheckout(payment, orderId, user) {
        if (typeof window.Razorpay !== 'function') {
            return Promise.reject(new Error('Razorpay Checkout did not load. Please try again.'));
        }

        return new Promise((resolve, reject) => {
            const checkout = new window.Razorpay({
                key: payment.key_id,
                amount: payment.amount,
                currency: payment.currency,
                name: 'SmartCart',
                description: `Payment for order #${orderId}`,
                order_id: payment.razorpay_order_id,
                prefill: {
                    name: user.name,
                    email: user.email,
                },
                theme: { color: '#32116b' },
                handler: async (response) => {
                    try {
                        const verification = await apiRequest('/api/products/payments/verify/', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({
                                order_id: orderId,
                                razorpay_order_id: response.razorpay_order_id,
                                razorpay_payment_id: response.razorpay_payment_id,
                                razorpay_signature: response.razorpay_signature,
                            }),
                        });
                        resolve(verification);
                    } catch (error) {
                        reject(error);
                    }
                },
                modal: {
                    ondismiss: () => reject(new Error(
                        'Payment was cancelled. Your cart has not been cleared.',
                    )),
                },
            });

            checkout.on('payment.failed', (response) => {
                const description = response.error && response.error.description;
                reject(new Error(description || 'Razorpay payment failed. Please try again.'));
            });
            checkout.open();
        });
    }

    function setProductImage(image, url) {
        image.onerror = () => {
            image.onerror = null;
            image.src = '/media/products/smartcart-placeholder.jpg';
        };
        image.src = url || '/media/products/smartcart-placeholder.jpg';
    }

    function formatPrice(value) {
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: 'INR',
        }).format(Number(value));
    }

    function logout() {
        clearSession();
    }

    return {
        apiRequest,
        formatPrice,
        initializeHeader,
        openRazorpayCheckout,
        requireAuth,
        requestShippingAddress,
        setProductImage,
    };
})();
