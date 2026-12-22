/**
 * Basalt Prefix-Cache & Tool-Batching Hygiene Extension for pi
 *
 * Place at ~/.pi/agent/extensions/basalt-hygiene.ts (auto-discovered by pi).
 * Scoped strictly to provider "basalt" so other providers stay untouched.
 * Uses `systemPromptOptions.sections` with a static constant string so turn-to-turn
 * prompt diffs stay empty and Basalt's prefix KV cache hits ~99%.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const BASALT_WORKFLOW_GUIDE = [
	"You are running on a local Basalt server with prefix KV caching and suffix speculative decoding. Follow these efficiency rules:",
	"- Batch independent tool calls in the same turn: read multiple files in parallel, apply independent edits together, and combine related shell checks with `&&` or `;` in one bash command instead of serial one-by-one turns.",
	"- Prefer targeted `edit` calls with concise, unique `oldText` anchors over full-file `write` rewrites so unchanged code stays intact and copy/suffix speculation accelerates edits.",
	"- Keep tool outputs and prose concise: inspect only the line ranges you need, avoid repeating large unchanged files in your reply, and run verification (`build && test`) once after applying a batch of edits.",
].join("\n");

export default function basaltHygiene(pi: ExtensionAPI) {
	pi.on("before_agent_start", async (event, ctx) => {
		if (ctx.model?.provider !== "basalt") {
			return;
		}
		if (event.systemPromptOptions) {
			event.systemPromptOptions.sections.basalt_workflow = BASALT_WORKFLOW_GUIDE;
		}
	});
}
