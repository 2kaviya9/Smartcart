const pageMessage = document.querySelector('[data-page-message]');
const wishlistItems = document.querySelector('[data-wishlist-items]');

if (smartCart.requireAuth()) {
    initializeWishlistPage();
}

async function initializeWishlistPage() {
    try {
        const user = await smartCart.initializeHeader();
        if (user.role !== 'buyer') {
            window.location.replace('/shop/');
            return;
        }

        await Promise.all([loadWishlist(), loadCartCount()]);
    } catch (error) {
        pageMessage.textContent = error.message;
    }
}

async function loadWishlist() {
    pageMessage.textContent = 'Loading your wishlist...';
    const wishlist = await smartCart.apiRequest('/api/products/wishlist/');
    document.querySelector('[data-wishlist-count]').textContent = wishlist.items.length;
    wishlistItems.replaceChildren();

    if (!wishlist.items.length) {
        const emptyState = document.createElement('p');
        emptyState.className = 'empty-state';
        emptyState.textContent = 'Your wishlist is empty.';
        wishlistItems.append(emptyState);
    } else {
        wishlist.items.forEach((item) => wishlistItems.append(createWishlistCard(item)));
    }

    pageMessage.textContent = '';
}

function createWishlistCard(item) {
    const product = item.product;
    const card = document.createElement('article');
    card.className = 'product-card';
    const image = document.createElement('img');
    image.className = 'product-image';
    image.alt = product.name;
    smartCart.setProductImage(image, product.image);
    const details = document.createElement('div');
    details.className = 'product-details';
    const category = document.createElement('p');
    category.className = 'product-category';
    category.textContent = product.category_name;
    const name = document.createElement('h2');
    name.textContent = product.name;
    const description = document.createElement('p');
    description.className = 'product-description';
    description.textContent = product.description;
    const price = document.createElement('p');
    price.className = 'product-price';
    price.textContent = smartCart.formatPrice(product.price);
    const actions = document.createElement('div');
    actions.className = 'product-actions';
    const quantityEditor = document.createElement('div');
    quantityEditor.className = 'quantity-editor wishlist-quantity-editor';
    const quantityLabel = document.createElement('label');
    quantityLabel.textContent = 'Quantity';
    const quantityInput = document.createElement('input');
    quantityInput.type = 'number';
    quantityInput.min = '1';
    quantityInput.max = String(product.quantity);
    quantityInput.value = String(item.quantity);
    quantityInput.disabled = product.quantity < 1;
    quantityInput.setAttribute('aria-label', `Quantity for ${product.name}`);
    quantityLabel.append(quantityInput);
    const updateQuantityButton = document.createElement('button');
    updateQuantityButton.type = 'button';
    updateQuantityButton.textContent = 'Update quantity';
    updateQuantityButton.disabled = product.quantity < 1;
    updateQuantityButton.addEventListener('click', () => updateWishlistQuantity(
        product.id,
        quantityInput,
        updateQuantityButton,
        actions,
    ));
    quantityEditor.append(quantityLabel, updateQuantityButton);

    const addToCartButton = document.createElement('button');
    addToCartButton.type = 'button';
    addToCartButton.textContent = 'Add to cart';
    addToCartButton.disabled = product.quantity < 1;
    addToCartButton.addEventListener('click', () => addToCart(
        product,
        quantityInput,
        actions,
    ));
    const removeButton = document.createElement('button');
    removeButton.type = 'button';
    removeButton.className = 'wishlist-action';
    removeButton.textContent = 'Remove from wishlist';
    removeButton.addEventListener('click', () => removeFromWishlist(product.id));
    const message = document.createElement('p');
    message.className = 'product-action-message';
    message.setAttribute('role', 'status');
    message.setAttribute('aria-live', 'polite');
    if (product.quantity < 1) {
        message.textContent = 'Out of stock. You can remove this saved item.';
    }
    actions.append(addToCartButton, removeButton, message);
    details.append(category, name, description, price, quantityEditor, actions);
    card.append(image, details);
    return card;
}

async function updateWishlistQuantity(productId, quantityInput, updateButton, actions) {
    if (!quantityInput.reportValidity()) {
        return;
    }

    updateButton.disabled = true;
    try {
        await smartCart.apiRequest(`/api/products/wishlist/items/${productId}/`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ quantity: Number(quantityInput.value) }),
        });
        await loadWishlist();
    } catch (error) {
        actions.querySelector('.product-action-message').textContent = error.message;
        updateButton.disabled = false;
    }
}

async function addToCart(product, quantityInput, actions) {
    if (!quantityInput.reportValidity()) {
        return;
    }

    const buttons = actions.querySelectorAll('button');
    const disabledStates = Array.from(buttons, (button) => button.disabled);
    buttons.forEach((button) => {
        button.disabled = true;
    });

    try {
        const cart = await smartCart.apiRequest('/api/products/cart/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                product: product.id,
                quantity: Number(quantityInput.value),
            }),
        });
        document.querySelector('[data-cart-count]').textContent = cart.total_quantity;
        actions.querySelector('.product-action-message').textContent = 'Added to your cart.';
    } catch (error) {
        actions.querySelector('.product-action-message').textContent = error.message;
    } finally {
        buttons.forEach((button, index) => {
            button.disabled = disabledStates[index];
        });
    }
}

async function removeFromWishlist(productId) {
    try {
        await smartCart.apiRequest(`/api/products/wishlist/items/${productId}/`, {
            method: 'DELETE',
        });
        await loadWishlist();
    } catch (error) {
        pageMessage.textContent = error.message;
    }
}

async function loadCartCount() {
    const cart = await smartCart.apiRequest('/api/products/cart/');
    document.querySelector('[data-cart-count]').textContent = cart.total_quantity;
}
