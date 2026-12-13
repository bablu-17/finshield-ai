import { NextRequest } from "next/server";

export const dynamic = "force-dynamic";

function resolveBackendBase(): string {
  const raw = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8010").trim();
  if (raw.startsWith("http://") || raw.startsWith("https://")) {
    return raw.replace(/\/+$/, "");
  }
  if (raw.includes(".onrender.com") && !raw.includes(":")) {
    return `https://${raw}`.replace(/\/+$/, "");
  }
  // Render `fromService.property: host` provides the bare service slug (e.g. `finshield-api-p9lj`)
  if (!raw.includes(".") && !raw.includes(":") && raw !== "localhost" && raw !== "backend") {
    return `https://${raw}.onrender.com`;
  }
  return `http://${raw}`.replace(/\/+$/, "");
}

async function proxyRequest(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<Response> {
  const { path } = await context.params;
  const search = req.nextUrl.search || "";
  const base = resolveBackendBase();
  const targetUrl = `${base}/api/${path.join("/")}${search}`;

  const headers = new Headers();
  const forwardHeaders = ["authorization", "content-type", "accept", "x-auth-token"];
  for (const key of forwardHeaders) {
    const val = req.headers.get(key);
    if (val) headers.set(key, val);
  }

  const hasBody = !["GET", "HEAD"].includes(req.method.toUpperCase());
  const body = hasBody ? await req.arrayBuffer() : undefined;

  try {
    const upstream = await fetch(targetUrl, {
      method: req.method,
      headers,
      body,
      cache: "no-store",
    });

    const respHeaders = new Headers();
    const ct = upstream.headers.get("content-type");
    if (ct) respHeaders.set("content-type", ct);
    const cd = upstream.headers.get("content-disposition");
    if (cd) respHeaders.set("content-disposition", cd);

    return new Response(upstream.body, {
      status: upstream.status,
      headers: respHeaders,
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Upstream connection error";
    return Response.json(
      { detail: `Backend unreachable at ${base}: ${msg}` },
      { status: 502 }
    );
  }
}

export async function GET(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}
export async function POST(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}
export async function PUT(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}
export async function PATCH(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}
export async function DELETE(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}
export async function OPTIONS(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  return proxyRequest(req, ctx);
}
