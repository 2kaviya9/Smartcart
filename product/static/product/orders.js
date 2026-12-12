const pageMessage = document.querySelector('[data-page-message]');
const ordersList = document.querySelector('[data-orders-list]');

if (smartCart.requireAuth()) {
    initializeOrdersPage();
}

async function initializeOrdersPage() {
    try {
        const user = await smartCart.initializeHeader();
        if (user.role !== 'buyer') {
            window.location.replace('/shop/');
            return;
        }
        await loadOrders();
    } catch (error) {
        pageMessage.textContent = error.message;
    }
}

async function loadOrders() {
    pageMessage.textContent = 'Loading your orders...';
    const orders = await smartCart.apiRequest('/api/products/orders/');
    ordersList.replaceChildren();

    if (!orders.length) {
        const emptyState = document.createElement('p');
        emptyState.className = 'empty-state';
        emptyState.textContent = 'You have not placed any orders yet.';
        ordersList.append(emptyState);
    } else {
        orders.forEach((order) => ordersList.append(createOrderCard(order)));
    }

    pageMessage.textContent = '';
}

function createOrderCard(order) {
    const card = document.createElement('article');
    card.className = 'order-card';

    const heading = document.createElement('div');
    heading.className = 'order-card-heading';
    const title = document.createElement('h2');
    title.textContent = `Order #${order.id}`;
    const date = document.createElement('time');
    date.dateTime = order.created_at;
    date.textContent = new Intl.DateTimeFormat('en-IN', {
        dateStyle: 'medium',
        timeStyle: 'short',
    }).format(new Date(order.created_at));
    heading.append(title, date);

    const statuses = document.createElement('div');
    statuses.className = 'order-statuses';
    statuses.append(
        createStatus('Order', order.status),
        createStatus('Payment', order.payment_status),
    );

    const address = document.createElement('p');
    address.className = 'order-address';
    address.textContent = order.shipping_address
        ? `Delivery address: ${order.shipping_address}`
        : 'No delivery address was recorded for this order.';

    const itemList = document.createElement('ul');
    itemList.className = 'order-items';
    order.items.forEach((item) => {
        const listItem = document.createElement('li');
        listItem.textContent =
            `${item.product_name} × ${item.quantity} — ${smartCart.formatPrice(item.unit_price)} each`;
        itemList.append(listItem);
    });

    const total = document.createElement('p');
    total.className = 'order-total';
    total.textContent = `Total: ${smartCart.formatPrice(order.total_amount)}`;
    card.append(heading, statuses, address, itemList, total);
    return card;
}

function createStatus(label, value) {
    const status = document.createElement('span');
    status.className = `order-status order-status-${value}`;
    status.textContent = `${label}: ${value}`;
    return status;
}
