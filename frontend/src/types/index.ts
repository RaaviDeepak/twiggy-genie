export interface UserPreferences {
  diet_type: "veg" | "vegan" | "jain" | "egg" | "nonveg";
  allergies: string[];
  preferred_cuisines: string[];
  default_city: string;
  max_budget?: number | null;
  spice_preference?: number | null;
}

export interface Address {
  id: number;
  label: string;
  address_line: string;
  city: string;
  pincode?: string | null;
  lat?: number | null;
  lng?: number | null;
  is_default: boolean;
}

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  phone?: string | null;
  role: "customer" | "restaurant_admin" | "platform_admin";
  is_active: boolean;
  preferences?: UserPreferences | null;
  addresses: Address[];
}

export interface AdminAnalytics {
  total_orders: number;
  total_customers: number;
  total_restaurants: number;
  total_revenue: number;
  active_orders: number;
}

export interface Coupon {
  id: number;
  code: string;
  description: string;
  discount_type: "percent" | "flat";
  discount_value: number;
  min_order_amount: number;
  max_discount?: number | null;
  one_time_per_user: boolean;
  is_active: boolean;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  image_url?: string | null;
  estimated_delivery_minutes?: number | null;
}

export interface MenuItem {
  id: string;
  restaurant_id: string;
  restaurant_name?: string | null;
  restaurant_city?: string | null;
  restaurant_cuisine?: string | null;
  restaurant_is_open?: boolean | null;
  name: string;
  description: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  price: number;
  prep_minutes: number;
  estimated_delivery_minutes?: number | null;
  rating: number;
  is_available: boolean;
  ingredients_known: boolean;
  allergens: string[];
  ingredients: string[];
  image_url?: string | null;
  match_reasons?: string[];
}

export interface CartItem {
  id: number;
  menu_item_id: string;
  name: string;
  restaurant_id: string;
  restaurant_name: string;
  veg_type: string;
  spice_level: number;
  quantity: number;
  unit_price: number;
  line_total: number;
  customizations: string;
  image_url?: string | null;
  allergens: string[];
}

export interface PricingBreakdown {
  subtotal: number;
  tax_amount: number;
  delivery_fee: number;
  discount_amount: number;
  total_amount: number;
  estimated_delivery_minutes: number;
  requires_extra_confirmation: boolean;
}

export interface Cart {
  restaurant_id?: string | null;
  restaurant_name?: string | null;
  items: CartItem[];
  pricing: PricingBreakdown;
}

export interface OrderItem {
  id: number;
  menu_item_id: string;
  item_name: string;
  quantity: number;
  unit_price: number;
  total_price: number;
  customizations: string;
}

export interface OrderStatusHistory {
  status: string;
  note: string;
  is_simulated: boolean;
  created_at: string;
}

export interface Order {
  id: string;
  user_id: number;
  restaurant_id: string;
  restaurant_name: string;
  delivery_address: string;
  status: string;
  subtotal: number;
  tax_amount: number;
  delivery_fee: number;
  discount_amount: number;
  total_amount: number;
  payment_method: string;
  payment_status: string;
  estimated_delivery_minutes: number;
  is_simulated_delivery: boolean;
  notes: string;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
  status_history: OrderStatusHistory[];
}

export interface ToolCallLog {
  tool: string;
  arguments: Record<string, unknown>;
  status: "Running" | "Completed" | "Failed";
  summary?: string;
  error?: string | null;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls: ToolCallLog[];
  recommendations: MenuItem[];
  created_at?: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}
