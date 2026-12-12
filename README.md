# Ad Ecommerce API

## Setup

Activate the virtual environment, install dependencies, and apply database migrations:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Deploy to Vercel

Vercel runs Django as a serverless function. Its local filesystem is temporary,
so production needs a persistent database and media store. This project is
configured for PostgreSQL (for example, Neon) and Cloudinary. Their free plans
have separate usage limits.

1. Create a PostgreSQL database and a Cloudinary account. Keep both connection
   URLs private.
2. Import this repository into Vercel. Set the project root to the directory
   containing `manage.py`, `requirements.txt`, and `vercel.json`.
3. Add these Vercel environment variables for Development, Preview, and
   Production:
   - `DEBUG=False`
   - `DJANGO_SECRET_KEY` — generate one with
     `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`
   - `DATABASE_URL` — the PostgreSQL connection URL (use the provider's SSL
     connection URL)
   - `CLOUDINARY_URL` — the Cloudinary API environment URL
   - `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` — test keys initially; use live
     keys only when ready to accept real payments
   - `ALLOWED_HOSTS` — optional; defaults to `*.vercel.app`, add your custom
     domain here if you use one
   - `CSRF_TRUSTED_ORIGINS` — add your custom domain as an `https://` origin if
     you use one
4. Deploy. Vercel detects the Django app from `manage.py` and collects static
   files during the build.
5. Link this local folder to the Vercel project with `vercel link`, then pull
   the environment variables and migrate the database. Upload the checked-in
   starter images to Cloudinary as well:

   ```powershell
   vercel env pull .env.local
   python manage.py migrate
   python manage.py sync_cloudinary_media
   ```

   Run those commands from the same project root. `.env.local` is ignored by
   Git. Local SQLite data is not copied to the production database; export and
   import it separately if you need to keep existing records.

## Razorpay test payments

Update the ignored `.env` file in the project root with your Razorpay **Test
Mode** credentials, then start Django:

```dotenv
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_test_key_secret
```

```powershell
python manage.py runserver
```

Environment variables already set on the server take precedence over `.env`.
Never put the Key Secret in JavaScript, commit it, or send it in chat. The
checkout sends an amount created from the server-side cart/order, verifies the
Razorpay signature and payment status on the server, and clears the cart only
after a captured payment. Configure automatic capture in the Razorpay dashboard;
authorized payments remain pending until captured. This sample does not include
webhook reconciliation, refunds, or inventory deduction.

## User authentication

All endpoints are under `/api/users/`.

- Browser pages: `/signup/` and `/login/`. They call the JWT endpoints below and
  store tokens in tab-scoped `sessionStorage` for the frontend to use.
- `UserProfile` is the project's custom auth user, extending Django's
  `AbstractUser`; username, email, password, name, phone number, and profile
  image are all stored on the same user model, with no one-to-one profile table.
- `POST signup/` — create an account with `username`, `email`, `password`,
  `password_confirm`, and `name`. `role` can be `buyer` or `seller` and defaults
  to `buyer`. `phone_number` and `profile_image` are optional.
  Returns the profile and JWT `access` and `refresh` tokens.
- `POST login/` — accepts `email` and `password`; returns the profile and JWT tokens.
- `POST token/refresh/` — accepts a `refresh` token and returns a new access token.
  Access tokens expire after 10 minutes; browser API requests automatically use
  the refresh token and retry after an access-token expiration. The refresh token
  uses SimpleJWT's default one-day lifetime, after which the user must sign in again.
- `GET` or `PATCH me/` — get or update the authenticated profile. Send the access
  token as `Authorization: Bearer <access>`.

Signup and profile updates accept JSON or multipart form data. Use multipart form
data when uploading a profile image.

## Product catalog

The `product` app defines `Category` and `Product` models. Products have a name,
unique `product_id`, required image, INR price, non-negative quantity, category,
and description. Categories cannot be deleted while products still reference
them. Products without an uploaded image use a local SmartCart placeholder.
The `/shop/` page displays the catalog to buyers and each seller's own products
to sellers. Sellers can add products with an image and price from that page.
The buyer catalog has horizontally scrolling category filters. Seeded sample
catalog data adds 50 sample products to each existing category, with unique
photos and per-product source and license links. Detailed photo attribution is
also listed in `product/static/product/sample-photo-credits.csv`.
Buyer product cards support adding/removing wishlist entries, adding/removing cart
items, and starting checkout for one item. The `/cart/` and `/wishlist/` pages
allow buyers to edit item quantities; the backend rejects quantities above the
product's available stock. The account header shows the buyer's name and phone
number. The `/orders/` page lists the buyer's orders, payment status, and saved
delivery address. Each order flow asks for a delivery address and stores that
address on the order. Cart checkout creates one pending order with price
snapshots for all cart items and starts Razorpay checkout. The cart is cleared
only after the backend verifies a captured payment. Inventory deduction is not
implemented.

- `GET` or `POST /api/products/cart/` — view the buyer's cart or add/increment a
  product. `PATCH /api/products/cart/items/<item_id>/` changes its quantity;
  `DELETE` removes it.
- `POST /api/products/cart/checkout/` — create a pending order from every cart
  item and return Razorpay checkout details. Requires `shipping_address`.
- `GET` or `POST /api/products/wishlist/` — view the buyer's wishlist or add a
  product. `PATCH /api/products/wishlist/items/<product_id>/` changes its
  quantity; `DELETE` removes it.
- `GET` or `POST /api/products/orders/` — list the buyer's orders or start
  Razorpay checkout for a product and quantity. Order creation requires
  `shipping_address`.
- `POST /api/products/payments/verify/` — verify a completed Razorpay payment
  on the server.

Cart, wishlist, and order endpoints are buyer-only. Each user's records are
isolated. A migration seeds four image-backed starter products and categories
for the buyer catalog.

Yes. With your Razorpay Test Mode keys, try this Indian Visa test card:

Card: 4100 2800 0000 1007
Expiry: Any future date
CVV: Any random value
OTP: Enter 4–10 digits to simulate success; fewer than 4 digits to simulate failure.ś