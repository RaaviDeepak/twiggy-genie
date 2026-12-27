import React from "react";
import { Flame, Clock, Star, Plus, ShieldCheck } from "lucide-react";
import type { MenuItem } from "../types";

interface DishCardProps {
  item: MenuItem;
  onAdd: (item: MenuItem) => void;
}

export const DishCard: React.FC<DishCardProps> = ({ item, onAdd }) => {
  const vegColor =
    item.veg_type === "veg"
      ? "border-emerald-600 text-emerald-600"
      : item.veg_type === "egg"
      ? "border-amber-500 text-amber-500"
      : "border-red-600 text-red-600";

  return (
    <div className="flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-white p-3.5 shadow-sm transition hover:shadow-md">
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className={`flex h-4 w-4 items-center justify-center rounded border ${vegColor}`}>
              <span className="h-2 w-2 rounded-full bg-current" />
            </span>
            <h4 className="font-bold text-slate-900">{item.name}</h4>
          </div>
          <span className="rounded-lg bg-plum-50 px-2 py-0.5 text-xs font-bold text-plum-800">
            ₹{item.price.toFixed(0)}
          </span>
        </div>

        {item.restaurant_name && (
          <p className="mt-1 text-xs font-medium text-slate-500">
            {item.restaurant_name} · {item.restaurant_cuisine}
          </p>
        )}

        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1">
            <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
            {item.rating.toFixed(1)}
          </span>
          <span className="inline-flex items-center gap-1">
            <Flame className="h-3.5 w-3.5 text-saffron-500" />
            Spice {item.spice_level}/5
          </span>
          {item.estimated_delivery_minutes && (
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5 text-plum-600" />
              {item.estimated_delivery_minutes}m
            </span>
          )}
          {item.jain_friendly && (
            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
              Jain
            </span>
          )}
        </div>

        {item.match_reasons && item.match_reasons.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1">
            {item.match_reasons.map((r) => (
              <span
                key={r}
                className="inline-flex items-center gap-1 rounded-full bg-saffron-50 px-2 py-0.5 text-[11px] font-medium text-saffron-700"
              >
                <ShieldCheck className="h-3 w-3" />
                {r}
              </span>
            ))}
          </div>
        )}
      </div>

      <button
        onClick={() => onAdd(item)}
        disabled={!item.is_available || item.restaurant_is_open === false}
        className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl bg-plum-700 py-2 text-xs font-bold text-white transition hover:bg-plum-800 disabled:bg-slate-200 disabled:text-slate-500"
      >
        <Plus className="h-3.5 w-3.5" />
        {item.restaurant_is_open === false ? "Restaurant Closed" : "Add to Cart"}
      </button>
    </div>
  );
};
