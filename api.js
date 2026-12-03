export async function api(path, data) {
    const options = {};
    if (data !== undefined) {
        const tokenResponse = await fetch('/api/csrf');
        if (!tokenResponse.ok) throw new Error('Could not prepare request');
        const {csrf_token} = await tokenResponse.json();
        options.method = 'POST';
        options.headers = {'Content-Type':'application/json','X-CSRF-Token':csrf_token};
        options.body = JSON.stringify(data);
    }
    const response = await fetch('/api/' + path, options);
    if (response.status === 401) location.replace('/login.html');
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Request failed');
    return result;
}
