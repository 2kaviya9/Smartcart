const pageMessage = document.querySelector('[data-page-message]');
const productGrid = document.querySelector('[data-product-grid]');
const productCount = document.querySelector('[data-product-count]');
const categoryFilters = document.querySelector('[data-category-filters]');
const productForm = document.querySelector('[data-product-form]');
const wishlistProductIds = new Set();
let accountRole = '';
let currentUser;
let categories = [];
let products = [];
let selectedCategoryId = 'all';

if (smartCart.requireAuth()) {
    initializeShop();
}

async function initializeShop() {
    try {
        const user = await smartCart.initializeHeader();
        currentUser = user;
        accountRole = user.role;
        await loadCategories();

        if (user.role === 'seller') {
            document.querySelector('[data-shop-title]').textContent = 'Your products';
            document.querySelector('[data-shop-description]').textContent =
                'Manage your own SmartCart product collection.';
            document.querySelector('[data-list-title]').textContent = 'Your product list';
            document.querySelector('[data-seller-panel]').hidden = false;
            productForm.addEventListener('submit', addProduct);
        } else {
            await Promise.all([loadCart(), loadWishlist()]);
        }

        await loadProducts();
    } catch (error) {
        pageMessage.textContent = error.message;
    }
}

async function loadCategories() {
    categories = await smartCart.apiRequest('/api/products/categories/');
    const categorySelect = document.querySelector('[data-product-form] [name="category"]');

    if (categorySelect) {
        categories.forEach((category) => {
            const option = document.createElement('option');
            option.value = category.id;
            option.textContent = category.name;
            categorySelect.append(option);
        });
    }

    renderCategoryFilters();
}

async function loadProducts() {
    pageMessage.textContent = 'Loading products...';
    products = await smartCart.apiRequest('/api/products/');
    renderCategoryFilters();
    renderProductGrid();
    pageMessage.textContent = '';
}

function renderCategoryFilters() {
    const categoryCounts = new Map();
    products.forEach((product) => {
        categoryCounts.set(
            product.category,
            (categoryCounts.get(product.category) || 0) + 1,
        );
    });

    const filterList = document.createElement('div');
    filterList.className = 'category-scroll-list';
    const filters = [
        { id: 'all', name: 'All products', count: products.length },
        ...categories.map((category) => ({
            id: String(category.id),
            name: category.name,
            count: categoryCounts.get(category.id) || 0,
        })),
    ];

    filters.forEach((filter) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'category-filter';
        button.dataset.categoryId = filter.id;
        button.setAttribute('aria-pressed', String(selectedCategoryId === filter.id));
        button.textContent = `${filter.name} (${filter.count})`;
        button.addEventListener('click', () => {
            selectedCategoryId = filter.id;
            filterList.querySelectorAll('.category-filter').forEach((item) => {
                item.setAttribute(
                    'aria-pressed',
                    String(item.dataset.categoryId === selectedCategoryId),
                );
            });
            renderProductGrid();
        });
        filterList.append(button);
    });

    categoryFilters.replaceChildren(filterList);
}

function renderProductGrid() {
    const visibleProducts = selectedCategoryId === 'all'
        ? products
        : products.filter((product) => String(product.category) === selectedCategoryId);
    productGrid.replaceChildren();
    productCount.textContent = selectedCategoryId === 'all'
        ? `${visibleProducts.length} ${visibleProducts.length === 1 ? 'item' : 'items'}`
        : `${visibleProducts.length} of ${products.length} items`;

    if (!visibleProducts.length) {
        const emptyState = document.createElement('p');
        emptyState.className = 'empty-state';
        emptyState.textContent = accountRole === 'seller'
            ? 'No products in this category yet.'
            : 'No products are available in this category right now.';
        productGrid.append(emptyState);
        return;
    }

    visibleProducts.forEach((product) => productGrid.append(createProductCard(product)));
}

function createProductCard(product) {
    const card = document.createElement('article');
    card.className = 'product-card';

    if (product.image) {
        const image = document.createElement('img');
        image.className = 'product-image';
        image.alt = product.name;
        image.loading = 'lazy';
        smartCart.setProductImage(image, product.image);
        card.append(image);
    } else {
        const image = document.createElement('img');
        image.className = 'product-image';
        image.alt = product.name;
        image.loading = 'lazy';
        smartCart.setProductImage(image);
        card.append(image);
    }

    if (product.image_credit) {
        const credit = document.createElement('p');
        credit.className = 'product-image-credit';
        const source = document.createElement('a');
        source.href = product.image_credit_url;
        source.target = '_blank';
        source.rel = 'noopener noreferrer';
        source.textContent = `Photo: ${product.image_credit}`;
        credit.append(source);
        if (product.image_license && product.image_license_url) {
            const separator = document.createTextNode(' · ');
            const license = document.createElement('a');
            license.href = product.image_license_url;
            license.target = '_blank';
            license.rel = 'noopener noreferrer';
            license.textContent = product.image_license;
            credit.append(separator, license);
        }
        card.append(credit);
    }

    const details = document.createElement('div');
    details.className = 'product-details';
    const category = document.createElement('p');
    category.className = 'product-category';
    category.textContent = product.category_name;
    const name = document.createElement('h3');
    name.textContent = product.name;
    const description = document.createElement('p');
    description.className = 'product-description';
    description.textContent = product.description;
    const price = document.createElement('p');
    price.className = 'product-price';
    price.textContent = Number(product.price) > 0
        ? smartCart.formatPrice(product.price)
        : 'Price not set';
    const stock = document.createElement('p');
    stock.className = 'product-stock';
    stock.textContent = `In stock: ${product.quantity}`;
    details.append(category, name, description, price, stock);

    if (accountRole === 'buyer') {
        details.append(createProductActions(product));
    }

    card.append(details);
    return card;
}

function createProductActions(product) {
    const actions = document.createElement('div');
    actions.className = 'product-actions';

    const addToCartButton = document.createElement('button');
    addToCartButton.type = 'button';
    addToCartButton.textContent = 'Add to cart';
    addToCartButton.disabled = product.quantity < 1 || Number(product.price) <= 0;
    addToCartButton.addEventListener('click', () => addToCart(product, actions));

    const wishlistButton = document.createElement('button');
    wishlistButton.type = 'button';
    wishlistButton.className = 'wishlist-action';
    wishlistButton.dataset.wishlistProduct = product.id;
    wishlistButton.textContent = wishlistProductIds.has(product.id)
        ? 'Remove from wishlist'
        : 'Add to wishlist';
    wishlistButton.addEventListener('click', () => toggleWishlist(product, actions));

    const orderButton = document.createElement('button');
    orderButton.type = 'button';
    orderButton.className = 'order-action';
    orderButton.textContent = 'Order now';
    orderButton.disabled = product.quantity < 1 || Number(product.price) <= 0;
    orderButton.addEventListener('click', () => orderNow(product, actions));

    const message = document.createElement('p');
    message.className = 'product-action-message';
    message.setAttribute('role', 'status');
    message.setAttribute('aria-live', 'polite');
    actions.append(addToCartButton, wishlistButton, orderButton, message);
    return actions;
}

async function addToCart(product, actions) {
    await performProductAction(actions, async () => {
        const cart = await smartCart.apiRequest('/api/products/cart/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ product: product.id, quantity: 1 }),
        });
        document.querySelector('[data-cart-count]').textContent = cart.total_quantity;
        setActionMessage(actions, 'Added to your cart.');
    });
}

async function toggleWishlist(product, actions) {
    await performProductAction(actions, async () => {
        if (wishlistProductIds.has(product.id)) {
            await smartCart.apiRequest(`/api/products/wishlist/items/${product.id}/`, {
                method: 'DELETE',
            });
            wishlistProductIds.delete(product.id);
            setActionMessage(actions, 'Removed from your wishlist.');
        } else {
            await smartCart.apiRequest('/api/products/wishlist/', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ product: product.id }),
            });
            wishlistProductIds.add(product.id);
            setActionMessage(actions, 'Added to your wishlist.');
        }
        updateWishlistButtons();
        document.querySelector('[data-wishlist-count]').textContent = wishlistProductIds.size;
    });
}

async function orderNow(product, actions) {
    await performProductAction(actions, async () => {
        const shippingAddress = await smartCart.requestShippingAddress();
        if (!shippingAddress) {
            setActionMessage(actions, 'Order cancelled. No order was placed.');
            return;
        }

        const checkout = await smartCart.apiRequest('/api/products/orders/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                product: product.id,
                quantity: 1,
                shipping_address: shippingAddress,
            }),
        });
        const payment = await smartCart.openRazorpayCheckout(
            checkout.payment,
            checkout.order.id,
            currentUser,
        );
        setActionMessage(
            actions,
            payment.payment_status === 'paid'
                ? `Order #${payment.order.id} paid. Total: ${smartCart.formatPrice(payment.order.total_amount)}.`
                : `Payment for order #${payment.order.id} is authorized and awaiting capture.`,
        );
    });
}

async function performProductAction(actions, action) {
    const buttons = actions.querySelectorAll('button');
    const disabledStates = Array.from(buttons, (button) => button.disabled);
    buttons.forEach((button) => {
        button.disabled = true;
    });
    setActionMessage(actions, 'Please wait...');

    try {
        await action();
    } catch (error) {
        setActionMessage(actions, error.message);
    } finally {
        buttons.forEach((button, index) => {
            button.disabled = disabledStates[index];
        });
    }
}

async function loadCart() {
    const cart = await smartCart.apiRequest('/api/products/cart/');
    document.querySelector('[data-cart-count]').textContent = cart.total_quantity;
}

async function loadWishlist() {
    const wishlist = await smartCart.apiRequest('/api/products/wishlist/');
    wishlistProductIds.clear();
    wishlist.items.forEach((item) => wishlistProductIds.add(item.product.id));
    document.querySelector('[data-wishlist-count]').textContent = wishlistProductIds.size;
}

function updateWishlistButtons() {
    document.querySelectorAll('[data-wishlist-product]').forEach((button) => {
        const productId = Number(button.dataset.wishlistProduct);
        button.textContent = wishlistProductIds.has(productId)
            ? 'Remove from wishlist'
            : 'Add to wishlist';
    });
}

function setActionMessage(actions, message) {
    actions.querySelector('.product-action-message').textContent = message;
}

async function addProduct(event) {
    event.preventDefault();
    const submitButton = productForm.querySelector('button[type="submit"]');
    const message = productForm.querySelector('[data-form-message]');
    submitButton.disabled = true;
    message.textContent = 'Adding product...';

    try {
        const formData = new FormData(productForm);
        await smartCart.apiRequest('/api/products/', {
            method: 'POST',
            body: formData,
        });
        productForm.reset();
        message.textContent = 'Product added.';
        await loadProducts();
    } catch (error) {
        message.textContent = error.message;
    } finally {
        submitButton.disabled = false;
    }
}

