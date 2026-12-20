/**
 * Injected entry point — installed at document start, before any page
 * script runs. Build output is embedded into the Python wheel as
 * ``lumiview/_bridge_client.py``.
 */

import { createClient, type LumiViewClient } from "./client";

declare const __LV_VERSION__: string;

/**
 * Install the deprecated 0.1.x ``window.lumiview`` alias.
 *
 * The legacy ``window`` plugin namespace maps to ``plugins.window``, matching
 * the old ``window.lumiview.window.*`` API. The alias is read-only and warns
 * once on first access; it will be removed in 0.3.0.
 */
function installLegacyAlias(client: LumiViewClient): void {
  if ("lumiview" in window) return;
  let warned = false;
  const legacy = new Proxy(client, {
    get(target, property, receiver) {
      if (property === "window") {
        return target.plugins["window"];
      }
      return Reflect.get(target, property, receiver);
    },
    has(target, property) {
      return property === "window" || Reflect.has(target, property);
    },
  });

  Object.defineProperty(window, "lumiview", {
    get() {
      if (!warned) {
        warned = true;
        console.warn(
          "LumiView: window.lumiview is deprecated; use window.__LUMIVIEW__ " +
            "instead (plugin APIs are under window.__LUMIVIEW__.plugins.<name>).",
        );
      }
      return legacy;
    },
    enumerable: false,
    configurable: false,
  });
}

const client = window.__LUMIVIEW__ ?? createClient(__LV_VERSION__);

if (!window.__LUMIVIEW__) {
  Object.defineProperty(window, "__LUMIVIEW__", {
    value: client,
    writable: false,
    enumerable: false, // keeps `Object.keys(window)` clean
    configurable: false,
  });
}

installLegacyAlias(client);
