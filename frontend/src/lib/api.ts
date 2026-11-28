const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8040/api/v1";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("eaic_access_token");
}

export function getStoredOrgId(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("eaic_active_org_id");
}

export function setStoredSession(
  accessToken: string,
  refreshToken: string,
  orgId?: string | null
): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("eaic_access_token", accessToken);
  localStorage.setItem("eaic_refresh_token", refreshToken);
  if (orgId) {
    localStorage.setItem("eaic_active_org_id", orgId);
  }
}

export function clearStoredSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem("eaic_access_token");
  localStorage.removeItem("eaic_refresh_token");
  localStorage.removeItem("eaic_active_org_id");
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const orgId = getStoredOrgId();
  const headers = new Headers(options.headers || {});

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (orgId) {
    headers.set("X-Organization-Id", orgId);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorMessage = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (typeof errBody.detail === "string") {
        errorMessage = errBody.detail;
      } else if (Array.isArray(errBody.detail)) {
        errorMessage = errBody.detail.map((e: { msg?: string }) => e.msg).join(", ");
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(errorMessage);
  }

  return response.json() as Promise<T>;
}

