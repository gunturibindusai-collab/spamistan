export async function api(path, data) {
  const url = "/api/" + path;
  const response = data === undefined
    ? await fetch(url)
    : await apiFetch(url, {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(data)
      });
  if (response.status === 401) location.replace("/login.html");
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Request failed");
  return result;
}
