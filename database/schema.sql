-- Twiggy Genie PostgreSQL Schema
-- Normalized 15-table schema preserving dataset identifiers (R001..R120, D0001..D3000)

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    phone VARCHAR(30),
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_users_email ON users(email);

CREATE TABLE IF NOT EXISTS user_preferences (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    diet_type VARCHAR(30) NOT NULL DEFAULT 'veg', -- veg, vegan, jain, egg, nonveg
    allergies JSONB NOT NULL DEFAULT '[]'::jsonb,
    preferred_cuisines JSONB NOT NULL DEFAULT '[]'::jsonb,
    default_city VARCHAR(100) DEFAULT 'Bengaluru',
    max_budget NUMERIC(10, 2),
    spice_preference INTEGER CHECK (spice_preference BETWEEN 0 AND 5),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS addresses (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label VARCHAR(50) NOT NULL DEFAULT 'Home',
    address_line TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    pincode VARCHAR(20),
    lat DOUBLE PRECISION,
    lng DOUBLE PRECISION,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_addresses_user_id ON addresses(user_id);

CREATE TABLE IF NOT EXISTS restaurants (
    id VARCHAR(32) PRIMARY KEY, -- Preserves R001..R120
    name VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    cuisine VARCHAR(100) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    rating NUMERIC(3, 2) NOT NULL DEFAULT 0.0,
    open_hours VARCHAR(50) NOT NULL DEFAULT '10:00-23:00',
    is_open BOOLEAN NOT NULL DEFAULT TRUE,
    price_band INTEGER NOT NULL DEFAULT 2 CHECK (price_band BETWEEN 1 AND 4),
    image_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_restaurants_city ON restaurants(city);
CREATE INDEX IF NOT EXISTS ix_restaurants_cuisine ON restaurants(cuisine);
CREATE INDEX IF NOT EXISTS ix_restaurants_is_open ON restaurants(is_open);
CREATE INDEX IF NOT EXISTS ix_restaurants_rating ON restaurants(rating DESC);

CREATE TABLE IF NOT EXISTS menu_categories (
    id SERIAL PRIMARY KEY,
    restaurant_id VARCHAR(32) NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE (restaurant_id, name)
);

CREATE INDEX IF NOT EXISTS ix_menu_categories_restaurant_id ON menu_categories(restaurant_id);

CREATE TABLE IF NOT EXISTS menu_items (
    id VARCHAR(32) PRIMARY KEY, -- Preserves D0001..D3000
    restaurant_id VARCHAR(32) NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    category_id INTEGER REFERENCES menu_categories(id) ON DELETE SET NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    veg_type VARCHAR(20) NOT NULL CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
    jain_friendly BOOLEAN NOT NULL DEFAULT FALSE,
    spice_level INTEGER NOT NULL DEFAULT 1 CHECK (spice_level BETWEEN 0 AND 5),
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    prep_minutes INTEGER NOT NULL DEFAULT 15 CHECK (prep_minutes >= 0),
    rating NUMERIC(3, 2) NOT NULL DEFAULT 0.0,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    ingredients_known BOOLEAN NOT NULL DEFAULT TRUE,
    image_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_menu_items_restaurant_id ON menu_items(restaurant_id);
CREATE INDEX IF NOT EXISTS ix_menu_items_veg_type ON menu_items(veg_type);
CREATE INDEX IF NOT EXISTS ix_menu_items_price ON menu_items(price);
CREATE INDEX IF NOT EXISTS ix_menu_items_spice_level ON menu_items(spice_level);
CREATE INDEX IF NOT EXISTS ix_menu_items_jain_friendly ON menu_items(jain_friendly);

CREATE TABLE IF NOT EXISTS menu_item_ingredients (
    id SERIAL PRIMARY KEY,
    menu_item_id VARCHAR(32) NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    ingredient_name VARCHAR(120) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_menu_item_ingredients_item_id ON menu_item_ingredients(menu_item_id);

CREATE TABLE IF NOT EXISTS menu_item_allergens (
    id SERIAL PRIMARY KEY,
    menu_item_id VARCHAR(32) NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    allergen_name VARCHAR(100) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_menu_item_allergens_item_id ON menu_item_allergens(menu_item_id);
CREATE INDEX IF NOT EXISTS ix_menu_item_allergens_name ON menu_item_allergens(allergen_name);

CREATE TABLE IF NOT EXISTS carts (
    id SERIAL PRIMARY KEY,
    user_id INTEGER UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id VARCHAR(32) REFERENCES restaurants(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cart_items (
    id SERIAL PRIMARY KEY,
    cart_id INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
    menu_item_id VARCHAR(32) NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    customizations TEXT DEFAULT '',
    unit_price NUMERIC(10, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (cart_id, menu_item_id, customizations)
);

CREATE INDEX IF NOT EXISTS ix_cart_items_cart_id ON cart_items(cart_id);

CREATE TABLE IF NOT EXISTS orders (
    id VARCHAR(36) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id VARCHAR(32) NOT NULL REFERENCES restaurants(id),
    address_id INTEGER REFERENCES addresses(id) ON DELETE SET NULL,
    delivery_address_snapshot TEXT NOT NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'Pending',
    subtotal NUMERIC(10, 2) NOT NULL,
    tax_amount NUMERIC(10, 2) NOT NULL,
    delivery_fee NUMERIC(10, 2) NOT NULL,
    discount_amount NUMERIC(10, 2) NOT NULL DEFAULT 0.0,
    total_amount NUMERIC(10, 2) NOT NULL,
    payment_method VARCHAR(50) NOT NULL DEFAULT 'UPI_MOCK',
    payment_status VARCHAR(30) NOT NULL DEFAULT 'PAID_MOCK',
    estimated_delivery_minutes INTEGER NOT NULL DEFAULT 30,
    confirmed_over_2000 BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_orders_user_id ON orders(user_id);
CREATE INDEX IF NOT EXISTS ix_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS ix_orders_created_at ON orders(created_at DESC);

CREATE TABLE IF NOT EXISTS order_items (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(36) NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id VARCHAR(32) NOT NULL REFERENCES menu_items(id),
    item_name_snapshot VARCHAR(255) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL,
    total_price NUMERIC(10, 2) NOT NULL,
    customizations TEXT DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_order_items_order_id ON order_items(order_id);

CREATE TABLE IF NOT EXISTS order_status_history (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(36) NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    status VARCHAR(40) NOT NULL,
    note TEXT DEFAULT '',
    is_simulated BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_order_status_history_order_id ON order_status_history(order_id);

CREATE TABLE IF NOT EXISTS conversations (
    id VARCHAR(36) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL DEFAULT 'New Food Chat',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_conversations_user_id ON conversations(user_id);

CREATE TABLE IF NOT EXISTS messages (
    id VARCHAR(36) PRIMARY KEY,
    conversation_id VARCHAR(36) NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    tool_calls_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_messages_conversation_id ON messages(conversation_id);
