import React, { useEffect, useState } from "react";
import { User, MapPin, ShieldAlert, Save, Plus, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { AuthModal } from "../components/AuthModal";

const ALLERGY_OPTIONS = ["peanut", "dairy", "shellfish", "gluten", "soy", "egg", "tree_nut"];

export const ProfilePage: React.FC = () => {
  const { user, refreshProfile, logoutAll } = useAuth();
  const [authOpen, setAuthOpen] = useState(false);

  const [dietType, setDietType] = useState("veg");
  const [allergies, setAllergies] = useState<string[]>([]);
  const [defaultCity, setDefaultCity] = useState("Bengaluru");
  const [maxBudget, setMaxBudget] = useState("");
  const [savedMsg, setSavedMsg] = useState("");

  const [addrLabel, setAddrLabel] = useState("Work");
  const [addrLine, setAddrLine] = useState("");
  const [addrCity, setAddrCity] = useState("Bengaluru");

  useEffect(() => {
    if (user?.preferences) {
      setDietType(user.preferences.diet_type || "veg");
      setAllergies(user.preferences.allergies || []);
      setDefaultCity(user.preferences.default_city || "Bengaluru");
      setMaxBudget(user.preferences.max_budget ? String(user.preferences.max_budget) : "");
    }
  }, [user]);

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <h2 className="text-2xl font-extrabold text-plum-900">Your Profile</h2>
        <p className="mt-2 text-sm text-slate-600">Sign in to manage dietary preferences, allergies, and saved addresses.</p>
        <button
          onClick={() => setAuthOpen(true)}
          className="mt-5 rounded-2xl bg-plum-700 px-6 py-3 text-sm font-bold text-white"
        >
          Sign In
        </button>
        <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} />
      </div>
    );
  }

  const toggleAllergy = (a: string) => {
    setAllergies((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const savePreferences = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.put("/api/v1/users/preferences", {
      diet_type: dietType,
      allergies,
      default_city: defaultCity,
      max_budget: maxBudget ? Number(maxBudget) : null,
    });
    await refreshProfile();
    setSavedMsg("Preferences saved!");
    setTimeout(() => setSavedMsg(""), 2500);
  };

  const addAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!addrLine.trim()) return;
    await api.post("/api/v1/users/addresses", {
      label: addrLabel,
      address_line: addrLine,
      city: addrCity,
      is_default: false,
    });
    setAddrLine("");
    await refreshProfile();
  };

  const deleteAddress = async (id: number) => {
    await api.delete(`/api/v1/users/addresses/${id}`);
    await refreshProfile();
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="mb-6 flex items-center gap-3 rounded-3xl border border-plum-100 bg-white p-6 shadow-sm">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-plum-100 text-plum-700">
          <User className="h-7 w-7" />
        </div>
        <div>
          <h1 className="text-xl font-extrabold text-plum-900">{user.full_name}</h1>
          <p className="text-sm text-slate-500">{user.email} · Role: {user.role}</p>
        </div>
        <button
          onClick={logoutAll}
          className="ml-auto rounded-xl border border-red-200 bg-red-50 px-3.5 py-2 text-xs font-bold text-red-700 hover:bg-red-100"
        >
          Logout All Sessions
        </button>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Dietary & Allergies */}
        <form onSubmit={savePreferences} className="rounded-3xl border border-plum-100 bg-white p-6 shadow-sm">
          <div className="mb-4 flex items-center gap-2 font-bold text-plum-900">
            <ShieldAlert className="h-5 w-5 text-saffron-500" />
            Dietary & Allergy Profile
          </div>

          <div className="space-y-4">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Diet Preference</label>
              <select
                value={dietType}
                onChange={(e) => setDietType(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              >
                <option value="veg">Vegetarian</option>
                <option value="vegan">Vegan</option>
                <option value="jain">Jain</option>
                <option value="egg">Eggetarian</option>
                <option value="nonveg">Non-Vegetarian</option>
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-600">Strict Allergies</label>
              <div className="flex flex-wrap gap-2">
                {ALLERGY_OPTIONS.map((a) => (
                  <button
                    type="button"
                    key={a}
                    onClick={() => toggleAllergy(a)}
                    className={`rounded-full px-3 py-1 text-xs font-bold capitalize transition ${
                      allergies.includes(a)
                        ? "bg-red-600 text-white"
                        : "border border-slate-200 bg-slate-50 text-slate-600"
                    }`}
                  >
                    {a.replace("_", " ")}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Default City</label>
                <select
                  value={defaultCity}
                  onChange={(e) => setDefaultCity(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                >
                  {["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"].map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Max Budget (₹)</label>
                <input
                  type="number"
                  value={maxBudget}
                  onChange={(e) => setMaxBudget(e.target.value)}
                  placeholder="400"
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </div>
            </div>

            {savedMsg && <p className="text-xs font-bold text-emerald-600">{savedMsg}</p>}

            <button
              type="submit"
              className="flex w-full items-center justify-center gap-2 rounded-2xl bg-plum-700 py-2.5 text-sm font-bold text-white hover:bg-plum-800"
            >
              <Save className="h-4 w-4" />
              Save Preferences
            </button>
          </div>
        </form>

        {/* Saved Addresses */}
        <div className="rounded-3xl border border-plum-100 bg-white p-6 shadow-sm">
          <div className="mb-4 flex items-center gap-2 font-bold text-plum-900">
            <MapPin className="h-5 w-5 text-saffron-500" />
            Saved Addresses
          </div>

          <div className="mb-4 space-y-2.5">
            {user.addresses.map((a) => (
              <div
                key={a.id}
                className="flex items-center justify-between rounded-2xl border border-slate-100 bg-[#FFFBF5] p-3 text-sm"
              >
                <div>
                  <p className="font-bold text-slate-900">
                    {a.label} {a.is_default && <span className="text-xs text-plum-600">(Default)</span>}
                  </p>
                  <p className="text-xs text-slate-500">
                    {a.address_line}, {a.city}
                  </p>
                </div>
                <button
                  onClick={() => deleteAddress(a.id)}
                  className="p-1.5 text-slate-400 hover:text-red-600"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>

          <form onSubmit={addAddress} className="space-y-2.5 border-t border-slate-100 pt-4">
            <div className="grid grid-cols-2 gap-2">
              <input
                value={addrLabel}
                onChange={(e) => setAddrLabel(e.target.value)}
                placeholder="Label (Home/Work)"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <select
                value={addrCity}
                onChange={(e) => setAddrCity(e.target.value)}
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              >
                {["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"].map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <input
              value={addrLine}
              onChange={(e) => setAddrLine(e.target.value)}
              placeholder="Street address..."
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
            />
            <button
              type="submit"
              className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-plum-200 bg-plum-50 py-2 text-xs font-bold text-plum-800 hover:bg-plum-100"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Address
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
