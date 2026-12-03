# API reference

JSON requests use the session cookie. For mutations, first GET /api/csrf and send its csrf_token value in X-CSRF-Token. Errors return an error string and an HTTP status.

| Method | Path under /api | Input | Response |
| --- | --- | --- | --- |
| POST | /register, /login, /logout | account fields or empty body for logout | account or confirmation |
| GET | /check-auth, /users, /conversations | session cookie | identity, directory, or direct conversation list |
| POST | /users | username, full_name, password | new account |
| GET, POST | /messages, /private-messages/{user} | limit, before, after or since ID for GET; content for POST | messages and has_more, or message_id |
| GET, POST | /rooms | name for POST | rooms with membership, or new room ID |
| POST | /rooms/{id}/join | {} | joined |
| POST | /rooms/{id}/presence | typing boolean | online, typing, last_seen per member |
| GET, POST | /rooms/{id}/messages | limit, after, before, q or message content | messages or new ID and reasons |
| POST | /rooms/{id}/messages/{post}/edit, /delete, /react | content, empty object, or emoji | ok |
| POST | /profile | full_name | updated full_name |
| POST | /spam-check | content, optional room | reasons |
| GET | /stats | session cookie | room counts, spam ratios, nonempty UTC hours and active users |

POST /api/rooms with `{"name":"Workshop"}` returns HTTP 201 and an object such as `{"id":1,"name":"Workshop"}`. POST /api/rooms/1/messages with `{"content":"Hello"}` returns a new ID and an empty reasons list for an ordinary first message. GET /api/rooms/1/messages?after=1 returns later messages in ascending ID order. GET /health returns `{"status":"ok"}`.
