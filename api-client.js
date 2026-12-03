// Keep the CSRF token in memory and refresh it after a session rotation.
let csrfRequest;

function getCsrfToken() {
    csrfRequest ??= fetch('/api/csrf').then(async response => {
        if (!response.ok) throw new Error('Could not initialize request protection');
        return (await response.json()).csrf_token;
    }).catch(error => {
        csrfRequest = undefined;
        throw error;
    });
    return csrfRequest;
}

async function apiFetch(path, options) {
    const send = async () => {
        const headers = new Headers(options.headers);
        headers.set('X-CSRF-Token', await getCsrfToken());
        return fetch(path, {...options, headers});
    };
    const response = await send();
    if (response.ok && (path === '/api/login' || path === '/api/register' || path === '/api/logout')) {
        csrfRequest = undefined;
    }
    if (response.status !== 403) return response;
    csrfRequest = undefined;
    return send();
}
