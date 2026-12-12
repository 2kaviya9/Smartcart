const pageMessage = document.querySelector('[data-page-message]');
const cartItems = document.querySelector('[data-cart-items]');
const checkoutSummary = document.querySelector('[data-checkout-summary]');
const checkoutButton = document.querySelector('[data-checkout]');
const checkoutMessage = document.querySelector('[data-checkout-message]');
let currentUser;

if (smartCart.requireAuth()) {
    initializeCartPage();
}

async function initializeCartPage() {
    try {
        const user = await smartCart.initializeHeader();
        if (user.role !== 'buyer') {
            window.location.replace('/shop/');
            return;
        }

        currentUser = user;
        checkoutButton.addEventListener('click', checkout);
        await Promise.all([loadCart(), loadWishlistCount()]);
    } catch (error) {
        pageMessage.textContent = error.message;
    }
}

async function loadCart() {
    pageMessage.textContent = 'Loading your cart...';
    const cart = await smartCart.apiRequest('/api/products/cart/');
    document.querySelector('[data-cart-count]').textContent = cart.total_quantity;
    document.querySelector('[data-cart-total]').textContent =
        smartCart.formatPrice(cart.total_amount);
    cartItems.replaceChildren();
    checkoutSummary.hidden = cart.items.length === 0;
    checkoutButton.disabled = cart.items.length === 0;

    if (!cart.items.length) {
        const emptyState = document.createElement('p');
        emptyState.className = 'empty-state';
        emptyState.textContent = 'Your cart is empty.';
        cartItems.append(emptyState);
    } else {
        cart.items.forEach((item) => cartItems.append(createCartItem(item)));
    }

    pageMessage.textContent = '';
}

function createCartItem(item) {
    const row = document.createElement('article');
    row.className = 'cart-page-item';
    const image = document.createElement('img');
    image.alt = item.product.name;
    smartCart.setProductImage(image, item.product.image);

    const details = document.createElement('div');
    details.className = 'cart-page-details';
    const category = document.createElement('p');
    category.className = 'product-category';
    category.textContent = item.product.category_name;
    const name = document.createElement('h2');
    name.textContent = item.product.name;
    const quantityEditor = document.createElement('div');
    quantityEditor.className = 'quantity-editor';
    const quantityLabel = document.createElement('label');
    quantityLabel.textContent = 'Quantity';
    const quantityInput = document.createElement('input');
    quantityInput.type = 'number';
    quantityInput.min = '1';
    quantityInput.max = String(item.product.quantity);
    quantityInput.value = String(item.quantity);
    quantityInput.disabled = item.product.quantity < 1;
    quantityInput.setAttribute('aria-label', `Quantity for ${item.product.name}`);
    quantityLabel.append(quantityInput);
    const updateButton = document.createElement('button');
    updateButton.type = 'button';
    updateButton.textContent = 'Update';
    updateButton.disabled = item.product.quantity < 1;
    updateButton.addEventListener('click', () => updateCartItem(
        item.id,
        quantityInput,
        updateButton,
    ));
    quantityEditor.append(quantityLabel, updateButton);
    const stock = document.createElement('p');
    stock.className = 'cart-item-stock';
    stock.textContent = item.product.quantity > 0
        ? `${item.product.quantity} available`
        : 'Out of stock';
    const unitPrice = document.createElement('p');
    unitPrice.className = 'cart-item-price';
    unitPrice.textContent = `Price: ${smartCart.formatPrice(item.product.price)} each`;
    const lineTotal = document.createElement('p');
    lineTotal.className = 'cart-item-total';
    lineTotal.textContent = `Subtotal: ${smartCart.formatPrice(item.line_total)}`;
    details.append(category, name, quantityEditor, stock, unitPrice, lineTotal);

    const removeButton = document.createElement('button');
    removeButton.type = 'button';
    removeButton.className = 'cart-remove';
    removeButton.textContent = 'Remove';
    removeButton.addEventListener('click', () => removeCartItem(item.id));
    row.append(image, details, removeButton);
    return row;
}

async function updateCartItem(itemId, quantityInput, updateButton) {
    if (!quantityInput.reportValidity()) {
        return;
    }

    updateButton.disabled = true;
    try {
        await smartCart.apiRequest(`/api/products/cart/items/${itemId}/`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ quantity: Number(quantityInput.value) }),
        });
        await loadCart();
    } catch (error) {
        pageMessage.textContent = error.message;
        updateButton.disabled = false;
    }
}

async function removeCartItem(itemId) {
    try {
        await smartCart.apiRequest(`/api/products/cart/items/${itemId}/`, {
            method: 'DELETE',
        });
        await loadCart();
    } catch (error) {
        pageMessage.textContent = error.message;
    }
}

async function checkout() {
    checkoutButton.disabled = true;
    checkoutMessage.textContent = 'Enter a delivery address to continue.';

    try {
        const shippingAddress = await smartCart.requestShippingAddress();
        if (!shippingAddress) {
            checkoutMessage.textContent = 'Checkout cancelled. No order was placed.';
            checkoutButton.disabled = false;
            return;
        }

        checkoutMessage.textContent = 'Starting secure Razorpay checkout...';
        const checkoutData = await smartCart.apiRequest('/api/products/cart/checkout/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ shipping_address: shippingAddress }),
        });
        const payment = await smartCart.openRazorpayCheckout(
            checkoutData.payment,
            checkoutData.order.id,
            currentUser,
        );
        if (payment.payment_status === 'paid') {
            await loadCart();
            checkoutMessage.textContent =
                `Payment successful. Order #${payment.order.id} is confirmed. Total: ${smartCart.formatPrice(payment.order.total_amount)}.`;
        } else {
            checkoutMessage.textContent =
                `Payment for order #${payment.order.id} is authorized and awaiting capture.`;
            checkoutButton.disabled = false;
        }
    } catch (error) {
        checkoutMessage.textContent = error.message;
        checkoutButton.disabled = false;
    }
}

async function loadWishlistCount() {
    const wishlist = await smartCart.apiRequest('/api/products/wishlist/');
    document.querySelector('[data-wishlist-count]').textContent = wishlist.items.length;
}
