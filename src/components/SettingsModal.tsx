import React, { useMemo, useState } from "react";
import {
  UserRound,          // Account
  CreditCard,         // Billing
  Palette,            // Appearance
  Bot,                // Your Agent
  SlidersHorizontal,  // Capabilities
  Bell,               // Notifications
  ShieldCheck,        // Privacy
  Heart,              // Wellbeing
  Plug,               // Plugins
  Code,               // Code
  Search,
  X,
} from "lucide-react";
import { LangCode, SUPPORTED_LANGUAGES, t } from "../i18n";

export type SettingsSectionId =
  | "account"
  | "billing"
  | "appearance"
  | "agent"
  | "capabilities"
  | "notifications"
  | "privacy"
  | "wellbeing"
  | "plugins"
  | "code";

export interface UserSettingsState {
  account: {
    avatarUrl: string;
    fullName: string;
    preferredName: string;
    greetByName: boolean;
    profession: string;
    twoFactorEnabled: boolean;
    devices: { id: string; name: string; location: string; signedIn: string; lastActive: string; current?: boolean }[];
    apiKeys: { id: string; label: string; prefix: string; createdAt: string }[];
  };
  language: LangCode;
  billing: { configured: boolean; plan: string; status: string };
  appearance: {
    theme: "dark" | "light" | "system";
    accent: "blue" | "purple" | "green" | "orange" | "rose";
    density: "compact" | "comfortable";
    fontSize: number;
    chatTextSize: number;
    sidebarStyle: "standard" | "rail";
    messageStyle: "rounded" | "standard";
    messageSpacing: "compact" | "relaxed";
    codeTheme: string;
    animations: boolean;
  };
  agent: {
    personality: "friendly" | "professional" | "creative" | "concise" | "detailed" | "technical";
    responseLength: "short" | "balanced" | "detailed";
    communication: "friendly" | "professional" | "beginner";
    creativity: boolean;
    memoryEnabled: boolean;
    savedPreferences: string;
  };
  capabilities: Record<string, { enabled: boolean; available: boolean }>;
  notifications: Record<string, boolean>;
  privacy: { historyEnabled: boolean; memoryEnabled: boolean; shareTelemetry: boolean };
  wellbeing: { usageReminders: boolean; sessionMinutes: number; breakReminders: boolean; quietStart: string; quietEnd: string };
  plugins: { id: string; name: string; description: string; status: "Connected" | "Not connected" | "Unavailable" | "Error"; enabled: boolean }[];
  code: { defaultLang: string; syntaxHighlight: boolean; theme: string; tabSize: number; wordWrap: boolean; fontSize: number; copyButton: boolean; executeCode: boolean };
}

interface Props {
  open: boolean;
  onClose: () => void;
  settings: UserSettingsState;
  onChange: (next: UserSettingsState) => void;
  onSave: (next: UserSettingsState) => Promise<void>;
  onExportData: () => Promise<void>;
  onClearHistory: () => Promise<void>;
  onDeleteAccount: () => Promise<void>;
}

const NAV_GROUPS: {
  label: string;
  items: { id: SettingsSectionId; labelKey: string; icon: React.ComponentType<{ className?: string }>; keywords: string[] }[];
}[] = [
  {
    label: "ACCOUNT",
    items: [
      { id: "account", labelKey: "account", icon: UserRound, keywords: ["profile", "password", "security", "2fa", "passkey", "api key"] },
      { id: "billing", labelKey: "billing", icon: CreditCard, keywords: ["plan", "invoice", "subscription", "payment"] },
    ],
  },
  {
    label: "PREFERENCES",
    items: [
      { id: "appearance", labelKey: "appearance", icon: Palette, keywords: ["dark", "light", "theme", "accent", "font", "language"] },
      { id: "agent", labelKey: "yourAgent", icon: Bot, keywords: ["personality", "memory", "tone", "creativity"] },
      { id: "capabilities", labelKey: "capabilities", icon: SlidersHorizontal, keywords: ["image", "video", "voice", "search", "upload"] },
      { id: "notifications", labelKey: "notifications", icon: Bell, keywords: ["alerts", "email", "updates"] },
      { id: "privacy", labelKey: "privacy", icon: ShieldCheck, keywords: ["export", "delete", "history", "data"] },
      { id: "wellbeing", labelKey: "wellbeing", icon: Heart, keywords: ["breaks", "quiet hours", "session"] },
    ],
  },
  {
    label: "INTEGRATIONS",
    items: [
      { id: "plugins", labelKey: "plugins", icon: Plug, keywords: ["mcp", "connector", "api"] },
      { id: "code", labelKey: "code", icon: Code, keywords: ["java", "python", "tab", "wrap", "editor"] },
    ],
  },
];

export const SettingsModal: React.FC<Props> = ({
  open,
  onClose,
  settings,
  onChange,
  onSave,
  onExportData,
  onClearHistory,
  onDeleteAccount,
}) => {
  const [active, setActive] = useState<SettingsSectionId>("account");
  const [query, setQuery] = useState("");
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [confirmDeleteAccount, setConfirmDeleteAccount] = useState(false);
  const [newKeyOnce, setNewKeyOnce] = useState<string | null>(null);

  const lang = settings.language;

  const filteredGroups = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return NAV_GROUPS;
    return NAV_GROUPS.map((g) => ({
      ...g,
      items: g.items.filter(
        (item) =>
          t(lang, item.labelKey).toLowerCase().includes(q) ||
          item.keywords.some((k) => k.includes(q))
      ),
    })).filter((g) => g.items.length > 0);
  }, [query, lang]);

  if (!open) return null;

  const handleSave = async () => {
    setSaving(true);
    setStatusMsg(null);
    try {
      await onSave(settings);
      setStatusMsg(t(lang, "saved"));
    } catch {
      setStatusMsg(t(lang, "errorGeneric"));
    } finally {
      setSaving(false);
    }
  };

  const createPluginKey = () => {
    const raw = `ak_live_${crypto.randomUUID().replace(/-/g, "").slice(0, 24)}`;
    const next: UserSettingsState = {
      ...settings,
      account: {
        ...settings.account,
        apiKeys: [
          ...settings.account.apiKeys,
          { id: crypto.randomUUID(), label: "Plugin Key", prefix: `${raw.slice(0, 11)}...`, createdAt: new Date().toISOString().slice(0, 10) },
        ],
      },
    };
    setNewKeyOnce(raw);
    onChange(next);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-2 sm:p-6">
      <div className="flex h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-neutral-800 bg-neutral-950 text-neutral-100 shadow-2xl">
        <header className="flex items-center justify-between border-b border-neutral-800 px-5 py-3.5">
          <h2 className="text-base font-semibold tracking-tight">{t(lang, "settings")}</h2>
          <button
            onClick={onClose}
            aria-label="Close settings"
            className="rounded-lg p-1.5 text-neutral-400 hover:bg-neutral-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        <div className="flex min-h-0 flex-1 flex-col md:flex-row">
          <aside className="w-full shrink-0 border-b border-neutral-800 bg-neutral-900/70 p-3 md:w-60 md:border-b-0 md:border-r md:overflow-y-auto">
            <div className="relative mb-3">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-neutral-500" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={t(lang, "searchSettings")}
                className="w-full rounded-lg border border-neutral-800 bg-neutral-950 py-1.5 pl-8 pr-3 text-sm text-neutral-100 placeholder:text-neutral-500 focus:border-neutral-600 focus:outline-none"
              />
            </div>

            <nav className="flex gap-1 overflow-x-auto md:flex-col md:overflow-visible">
              {filteredGroups.map((group) => (
                <div key={group.label} className="mb-2 shrink-0 md:shrink">
                  <div className="hidden px-2.5 py-1 text-[11px] font-medium tracking-wider text-neutral-500 md:block">
                    {group.label}
                  </div>
                  <div className="flex gap-1 md:flex-col">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      const isActive = active === item.id;
                      return (
                        <button
                          key={item.id}
                          onClick={() => setActive(item.id)}
                          className={`flex items-center gap-2.5 whitespace-nowrap rounded-lg px-2.5 py-2 text-sm transition ${
                            isActive
                              ? "bg-neutral-800 font-medium text-white"
                              : "text-neutral-400 hover:bg-neutral-800/60 hover:text-neutral-200"
                          }`}
                        >
                          <Icon className="h-4 w-4 shrink-0" />
                          <span>{t(lang, item.labelKey)}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </nav>
          </aside>

          <main className="min-h-0 flex-1 overflow-y-auto p-5 sm:p-6">
            {active === "account" && (
              <section className="space-y-6">
                <h3 className="text-lg font-semibold">{t(lang, "account")}</h3>
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">Full name</span>
                    <input
                      value={settings.account.fullName}
                      onChange={(e) => onChange({ ...settings, account: { ...settings.account, fullName: e.target.value } })}
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    />
                  </label>
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">Preferred name</span>
                    <input
                      value={settings.account.preferredName}
                      onChange={(e) => onChange({ ...settings, account: { ...settings.account, preferredName: e.target.value } })}
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    />
                  </label>
                </div>
                <label className="flex items-center justify-between rounded-xl border border-neutral-800 bg-neutral-900/60 p-3.5 text-sm">
                  <span>Greet me by name</span>
                  <input
                    type="checkbox"
                    checked={settings.account.greetByName}
                    onChange={(e) => onChange({ ...settings, account: { ...settings.account, greetByName: e.target.checked } })}
                  />
                </label>
                <div className="border-t border-neutral-800 pt-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-sm font-medium">Plugin API Keys</div>
                      <div className="text-xs text-neutral-400">Full secret keys are shown once on creation.</div>
                    </div>
                    <button onClick={createPluginKey} className="rounded-lg border border-neutral-700 px-3 py-1.5 text-xs hover:bg-neutral-800">
                      Create key
                    </button>
                  </div>
                  {newKeyOnce && (
                    <div className="rounded-lg border border-amber-500/40 bg-amber-950/30 p-3 text-xs font-mono text-amber-200">
                      Copy now: {newKeyOnce}
                    </div>
                  )}
                  {settings.account.apiKeys.map((k) => (
                    <div key={k.id} className="flex items-center justify-between rounded-lg border border-neutral-800 px-3 py-2 text-xs">
                      <span>{k.label} · <code>{k.prefix}</code></span>
                      <button
                        onClick={() =>
                          onChange({
                            ...settings,
                            account: { ...settings.account, apiKeys: settings.account.apiKeys.filter((x) => x.id !== k.id) },
                          })
                        }
                        className="text-rose-400 hover:underline"
                      >
                        Revoke
                      </button>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {active === "billing" && (
              <section className="space-y-4">
                <h3 className="text-lg font-semibold">{t(lang, "billing")}</h3>
                {!settings.billing.configured ? (
                  <div className="rounded-xl border border-neutral-800 bg-neutral-900/60 p-4 text-sm text-neutral-300">
                    Billing provider is not configured in this environment. No fake invoices or charges are shown.
                  </div>
                ) : (
                  <div className="rounded-xl border border-neutral-800 bg-neutral-900/60 p-4 text-sm">
                    Plan: <strong>{settings.billing.plan}</strong> · Status: {settings.billing.status}
                  </div>
                )}
              </section>
            )}

            {active === "appearance" && (
              <section className="space-y-5">
                <h3 className="text-lg font-semibold">{t(lang, "appearance")}</h3>
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">{t(lang, "language")}</span>
                    <select
                      value={settings.language}
                      onChange={(e) => onChange({ ...settings, language: e.target.value as LangCode })}
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    >
                      {SUPPORTED_LANGUAGES.map((l) => (
                        <option key={l.code} value={l.code}>
                          {l.label} — {l.native}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">Theme</span>
                    <select
                      value={settings.appearance.theme}
                      onChange={(e) =>
                        onChange({ ...settings, appearance: { ...settings.appearance, theme: e.target.value as "dark" | "light" | "system" } })
                      }
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    >
                      <option value="dark">Dark</option>
                      <option value="light">Light</option>
                      <option value="system">System default</option>
                    </select>
                  </label>
                </div>
              </section>
            )}

            {active === "agent" && (
              <section className="space-y-4">
                <h3 className="text-lg font-semibold">{t(lang, "yourAgent")}</h3>
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">Personality</span>
                    <select
                      value={settings.agent.personality}
                      onChange={(e) =>
                        onChange({ ...settings, agent: { ...settings.agent, personality: e.target.value as UserSettingsState["agent"]["personality"] } })
                      }
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    >
                      {["friendly", "professional", "creative", "concise", "detailed", "technical"].map((p) => (
                        <option key={p} value={p}>{p}</option>
                      ))}
                    </select>
                  </label>
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">Response length</span>
                    <select
                      value={settings.agent.responseLength}
                      onChange={(e) =>
                        onChange({ ...settings, agent: { ...settings.agent, responseLength: e.target.value as UserSettingsState["agent"]["responseLength"] } })
                      }
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    >
                      <option value="short">Short</option>
                      <option value="balanced">Balanced</option>
                      <option value="detailed">Detailed</option>
                    </select>
                  </label>
                </div>
                <textarea
                  rows={3}
                  value={settings.agent.savedPreferences}
                  onChange={(e) => onChange({ ...settings, agent: { ...settings.agent, savedPreferences: e.target.value } })}
                  placeholder="Custom agent instructions..."
                  className="w-full rounded-lg border border-neutral-800 bg-neutral-900 p-3 text-sm"
                />
              </section>
            )}

            {active === "capabilities" && (
              <section className="space-y-3">
                <h3 className="text-lg font-semibold">{t(lang, "capabilities")}</h3>
                {Object.entries(settings.capabilities).map(([key, cap]) => (
                  <label key={key} className="flex items-center justify-between rounded-xl border border-neutral-800 bg-neutral-900/60 px-4 py-3 text-sm">
                    <span>
                      {key.replace(/_/g, " ")}{" "}
                      {!cap.available && <span className="ml-2 rounded bg-neutral-800 px-2 py-0.5 text-xs text-neutral-400">Unavailable</span>}
                    </span>
                    <input
                      type="checkbox"
                      disabled={!cap.available}
                      checked={cap.available && cap.enabled}
                      onChange={(e) =>
                        onChange({
                          ...settings,
                          capabilities: { ...settings.capabilities, [key]: { ...cap, enabled: e.target.checked } },
                        })
                      }
                    />
                  </label>
                ))}
              </section>
            )}

            {active === "notifications" && (
              <section className="space-y-3">
                <h3 className="text-lg font-semibold">{t(lang, "notifications")}</h3>
                {Object.entries(settings.notifications).map(([key, val]) => (
                  <label key={key} className="flex items-center justify-between rounded-xl border border-neutral-800 bg-neutral-900/60 px-4 py-3 text-sm">
                    <span>{key.replace(/_/g, " ")}</span>
                    <input
                      type="checkbox"
                      checked={val}
                      onChange={(e) => onChange({ ...settings, notifications: { ...settings.notifications, [key]: e.target.checked } })}
                    />
                  </label>
                ))}
              </section>
            )}

            {active === "privacy" && (
              <section className="space-y-4">
                <h3 className="text-lg font-semibold">{t(lang, "privacy")}</h3>
                <div className="flex flex-wrap gap-2.5">
                  <button onClick={onExportData} className="rounded-lg border border-neutral-700 px-3.5 py-2 text-sm hover:bg-neutral-800">
                    Download my data
                  </button>
                  <button onClick={onClearHistory} className="rounded-lg border border-neutral-700 px-3.5 py-2 text-sm hover:bg-neutral-800">
                    Clear conversation history
                  </button>
                  <button
                    onClick={() => setConfirmDeleteAccount(true)}
                    className="rounded-lg border border-rose-500/50 px-3.5 py-2 text-sm text-rose-300 hover:bg-rose-950/40"
                  >
                    Delete account data
                  </button>
                </div>
                {confirmDeleteAccount && (
                  <div className="rounded-xl border border-rose-500/40 bg-rose-950/30 p-4 text-sm space-y-3">
                    <p>{t(lang, "deleteConfirm")}</p>
                    <div className="flex gap-2">
                      <button
                        onClick={async () => {
                          await onDeleteAccount();
                          setConfirmDeleteAccount(false);
                        }}
                        className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white"
                      >
                        Confirm delete
                      </button>
                      <button onClick={() => setConfirmDeleteAccount(false)} className="rounded-lg border border-neutral-700 px-3 py-1.5 text-xs">
                        Cancel
                      </button>
                    </div>
                  </div>
                )}
              </section>
            )}

            {active === "wellbeing" && (
              <section className="space-y-4">
                <h3 className="text-lg font-semibold">{t(lang, "wellbeing")}</h3>
                <label className="flex items-center justify-between rounded-xl border border-neutral-800 bg-neutral-900/60 p-3.5 text-sm">
                  <span>Break reminders</span>
                  <input
                    type="checkbox"
                    checked={settings.wellbeing.breakReminders}
                    onChange={(e) => onChange({ ...settings, wellbeing: { ...settings.wellbeing, breakReminders: e.target.checked } })}
                  />
                </label>
                <div className="grid gap-4 sm:grid-cols-2">
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">Quiet hours start</span>
                    <input
                      type="time"
                      value={settings.wellbeing.quietStart}
                      onChange={(e) => onChange({ ...settings, wellbeing: { ...settings.wellbeing, quietStart: e.target.value } })}
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    />
                  </label>
                  <label className="space-y-1 text-sm">
                    <span className="text-neutral-400">Quiet hours end</span>
                    <input
                      type="time"
                      value={settings.wellbeing.quietEnd}
                      onChange={(e) => onChange({ ...settings, wellbeing: { ...settings.wellbeing, quietEnd: e.target.value } })}
                      className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                    />
                  </label>
                </div>
              </section>
            )}

            {active === "plugins" && (
              <section className="space-y-3">
                <h3 className="text-lg font-semibold">{t(lang, "plugins")}</h3>
                {settings.plugins.map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded-xl border border-neutral-800 bg-neutral-900/60 p-4">
                    <div>
                      <div className="text-sm font-medium">{p.name} <span className="ml-2 text-xs text-neutral-400">({p.status})</span></div>
                      <div className="text-xs text-neutral-400">{p.description}</div>
                    </div>
                    <input
                      type="checkbox"
                      disabled={p.status === "Unavailable"}
                      checked={p.enabled}
                      onChange={(e) =>
                        onChange({
                          ...settings,
                          plugins: settings.plugins.map((x) => (x.id === p.id ? { ...x, enabled: e.target.checked } : x)),
                        })
                      }
                    />
                  </div>
                ))}
              </section>
            )}

            {active === "code" && (
              <section className="grid gap-4 sm:grid-cols-2">
                <h3 className="col-span-full text-lg font-semibold">{t(lang, "code")}</h3>
                <label className="space-y-1 text-sm">
                  <span className="text-neutral-400">Default language</span>
                  <select
                    value={settings.code.defaultLang}
                    onChange={(e) => onChange({ ...settings, code: { ...settings.code, defaultLang: e.target.value } })}
                    className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                  >
                    {["python", "java", "javascript", "typescript", "c", "cpp"].map((l) => (
                      <option key={l} value={l}>{l}</option>
                    ))}
                  </select>
                </label>
                <label className="space-y-1 text-sm">
                  <span className="text-neutral-400">Tab size</span>
                  <input
                    type="number"
                    min={2}
                    max={8}
                    value={settings.code.tabSize}
                    onChange={(e) => onChange({ ...settings, code: { ...settings.code, tabSize: Number(e.target.value) || 4 } })}
                    className="w-full rounded-lg border border-neutral-800 bg-neutral-900 px-3 py-2"
                  />
                </label>
                <label className="flex items-center justify-between rounded-xl border border-neutral-800 bg-neutral-900/60 p-3 text-sm">
                  <span>Word wrap</span>
                  <input
                    type="checkbox"
                    checked={settings.code.wordWrap}
                    onChange={(e) => onChange({ ...settings, code: { ...settings.code, wordWrap: e.target.checked } })}
                  />
                </label>
                <label className="flex items-center justify-between rounded-xl border border-neutral-800 bg-neutral-900/60 p-3 text-sm">
                  <span>Copy code button</span>
                  <input
                    type="checkbox"
                    checked={settings.code.copyButton}
                    onChange={(e) => onChange({ ...settings, code: { ...settings.code, copyButton: e.target.checked } })}
                  />
                </label>
              </section>
            )}
          </main>
        </div>

        <footer className="flex items-center justify-between border-t border-neutral-800 px-5 py-3">
          <span className="text-xs text-neutral-400">{statusMsg ?? ""}</span>
          <div className="flex gap-2">
            <button onClick={onClose} className="rounded-lg border border-neutral-700 px-4 py-1.5 text-sm hover:bg-neutral-800">
              Close
            </button>
            <button
              disabled={saving}
              onClick={handleSave}
              className="rounded-lg bg-white px-4 py-1.5 text-sm font-medium text-neutral-950 hover:bg-neutral-200 disabled:opacity-50"
            >
              {saving ? "..." : t(lang, "saveChanges")}
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
};