import { api } from "./api.js";
import { state } from "./state.js";
import { el, button, formatted } from "./ui.js";

const $ = (id) => document.getElementById(id);
const run = (fn) => async (event) => {
  event?.preventDefault();
  try {
    await fn(event);
    $("status").textContent = "";
  } catch (e) {
    $("status").textContent = e.message;
  }
};
const path = () => "rooms/" + state.room.id;
const date = (seconds) => new Date(seconds * 1000).toLocaleString();
const panel = $("posts");
function view(title, room = null) {
  state.room = room;
  state.version++;
  state.posts = [];
  state.typingUntil = 0;
  $("heading").textContent = title;
  $("channel").hidden = !room;
  $("details").replaceChildren();
  $("results").replaceChildren();
  panel.replaceChildren();
  $("compose").reset();
  $("search").reset();
  $("presence").textContent = "";
  $("jump").hidden = true;
}
async function list() {
  const { rooms } = await api("rooms");
  $("rooms").replaceChildren(
    ...rooms.map((room) =>
      button(
        (room.joined ? "# " : "Join #") + room.name,
        run(async () => {
          if (!room.joined) await api("rooms/" + room.id + "/join", {});
          view(room.name, room);
          await refresh();
          await presence();
          await list();
        }),
      ),
    ),
  );
}
async function mutate(id, action, data) {
  await api(path() + "/messages/" + id + "/" + action, data);
  await refresh();
}
function draw() {
  panel.replaceChildren(
    ...state.posts.map((post) => {
      const node = el("article");
      node.id = "post-" + post.id;
      node.tabIndex = -1;
      node.append(
        el("strong", post.full_name),
        el(
          "small",
          " · " + date(post.created) + (post.edited ? " · edited" : ""),
        ),
        formatted(post.content),
      );
      if (post.flags) {
        node.className = "flagged";
        node.append(el("p", "Flagged as spam · " + post.flags));
      }
      for (const emoji of ["👍", "❤️", "🎉"]) {
        const count = post.reactions.find((r) => r.emoji === emoji)?.count || 0;
        node.append(
          button(
            emoji + " " + count,
            run(() => mutate(post.id, "react", { emoji })),
          ),
        );
      }
      if (post.user === state.user.id)
        node.append(
          button(
            "Edit",
            run(async () => {
              const content = prompt("Edit message", post.content);
              if (content?.trim()) await mutate(post.id, "edit", { content });
            }),
          ),
          button(
            "Delete",
            run(async () => {
              if (confirm("Delete your message?"))
                await mutate(post.id, "delete", {});
            }),
          ),
        );
      return node;
    }),
  );
  if (!state.posts.length) panel.append(el("p", "No messages yet."));
}
async function refresh() {
  if (!state.room) return;
  const version = state.version,
    old = state.posts,
    first = old[0]?.id;
  const near = panel.scrollHeight - panel.clientHeight - panel.scrollTop < 80;
  const endpoint = path() + "/messages";
  let { messages } = await api(endpoint);
  // Catch up across a burst larger than the most recent page.
  const last = old.at(-1)?.id;
  if (last && messages.length === 50 && messages[0].id > last) {
    let cursor = last;
    const backlog = [];
    while (cursor < messages[0].id) {
      const page = (await api(endpoint + "?after=" + cursor)).messages;
      if (!page.length || version !== state.version) break;
      backlog.push(...page.filter(post => post.id < messages[0].id));
      cursor = page.at(-1).id;
    }
    messages = [...backlog, ...messages];
  }
  if (version !== state.version || state.posts !== old) return;
  const merged =
    messages.length >= 50 && first < messages[0].id
      ? [...old.filter((p) => p.id < messages[0].id), ...messages]
      : messages;
  if (
    JSON.stringify(merged) !== JSON.stringify(old) ||
    !panel.children.length
  ) {
    const top = panel.scrollTop;
    state.posts = merged;
    draw();
    if (near) panel.scrollTop = panel.scrollHeight;
    else {
      panel.scrollTop = top;
      $("jump").hidden = false;
    }
  }
}
async function presence() {
  if (!state.room) return;
  const version = state.version;
  const { users } = await api(path() + "/presence", {
    typing: Date.now() < state.typingUntil,
  });
  if (version === state.version)
    $("presence").textContent = users
      .map(
        (u) =>
          u.username +
          (u.typing
            ? " typing…"
            : u.online
              ? " online"
              : u.last_seen
                ? " last seen " + date(u.last_seen)
                : ""),
      )
      .join(" · ");
}
$("create").onsubmit = run(async () => {
  const name = $("create").elements.name.value;
  const room = await api("rooms", { name });
  $("create").reset();
  view(room.name, room);
  await list();
  await refresh();
});
$("compose").onsubmit = run(async () => {
  const box = $("compose").elements.content;
  const version = state.version;
  await api(path() + "/messages", { content: box.value });
  if (version === state.version) {
    box.value = "";
    state.typingUntil = 0;
    await refresh();
  }
});
$("compose").elements.content.onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $("compose").requestSubmit();
  }
};
$("compose").elements.content.oninput = () => {
  if (Date.now() > state.typingUntil) {
    state.typingUntil = Date.now() + 4500;
    run(presence)();
  } else state.typingUntil = Date.now() + 4500;
};
$("older").onclick = run(async () => {
  const version = state.version;
  const first = state.posts[0]?.id;
  if (!first) return;
  const { messages } = await api(path() + "/messages?before=" + first);
  if (version !== state.version) return;
  const height = panel.scrollHeight;
  state.posts = [
    ...messages,
    ...state.posts.filter((p) => !messages.some((m) => m.id === p.id)),
  ];
  draw();
  panel.scrollTop += panel.scrollHeight - height;
});
$("jump").onclick = () => {
  panel.scrollTop = panel.scrollHeight;
  $("jump").hidden = true;
};
$("search").onsubmit = run(async () => {
  const version = state.version;
  const { messages } = await api(
    path() +
      "/messages?q=" +
      encodeURIComponent($("search").elements.query.value),
  );
  if (version !== state.version) return;
  $("results").replaceChildren(
    ...messages.map((m) =>
      button(
        m.content.slice(0, 70),
        run(async () => {
          const found = await api(path() + "/messages?before=" + (m.id + 1));
          if (version !== state.version) return;
          state.posts = found.messages;
          draw();
          document.getElementById("post-" + m.id)?.focus();
        }),
      ),
    ),
  );
  if (!messages.length) $("results").textContent = "No matching messages.";
});
$("profile").onclick = run(async () => {
  const { user } = await api("check-auth");
  view("My profile");
  const name = el("input");
  name.value = user.full_name;
  name.maxLength = 100;
  const label = el("label", "Display name");
  label.append(name);
  $("details").append(
    el(
      "strong",
      user.full_name
        .split(/\s+/)
        .map((x) => x[0])
        .slice(0, 2)
        .join(""),
    ),
    label,
    button(
      "Save",
      run(async () => {
        await api("profile", { full_name: name.value });
        $("profile").click();
      }),
    ),
  );
});
$("stats").onclick = run(async () => {
  const data = await api("stats");
  view("Channel activity");
  const box = $("details");
  box.append(el("p", data.active_users + " active users"));
  for (const r of data.rooms)
    box.append(
      el(
        "p",
        r.name +
          " · " +
          r.messages +
          " messages · " +
          Math.round(r.spam_ratio * 100) +
          "% flagged",
      ),
    );
  box.append(el("h2", "Messages per hour (UTC)"));
  for (const h of data.hours) {
    const bar = el("meter");
    bar.max = Math.max(...data.hours.map((x) => x.messages));
    bar.value = h.messages;
    box.append(el("p", h.hour + " · " + h.messages), bar);
  }
});
document.documentElement.dataset.theme =
  localStorage.getItem("theme") || "light";
$("theme").onclick = () => {
  const t =
    document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = t;
  localStorage.setItem("theme", t);
};
window.addEventListener("offline", () => {
  $("status").textContent = "Offline. Reconnecting when the network returns.";
});
async function poll() {
  try {
    if (state.room) {
      await refresh();
      await presence();
    }
    $("status").textContent = "";
  } catch {
    $("status").textContent = "Connection interrupted. Retrying…";
  } finally {
    setTimeout(poll, 5000);
  }
}
await run(async () => {
  state.user = (await api("check-auth")).user;
  await list();
})();
poll();

$("logout").onclick = run(async () => {
  await api("logout", {});
  location.replace("/login.html");
});
