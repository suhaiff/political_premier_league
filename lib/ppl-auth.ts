export type PplRoleAssignment = {
  name: "admin" | "owner" | "player" | "viewer"
  scope: "GLOBAL" | "SEASON"
  season_id: string | null
}

export type PplAuthMe = {
  user_id: string
  email: string | null
  profile: {
    id: string
    display_name: string | null
    avatar_url: string | null
  }
  roles: PplRoleAssignment[]
}

export function getPplApiUrl() {
  return process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
}

export async function getPplAuthMe(accessToken: string): Promise<PplAuthMe> {
  const response = await fetch(`${getPplApiUrl()}/api/v1/auth/me`, {
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  })

  if (!response.ok) {
    throw new Error("Could not authenticate with the PPL backend.")
  }

  return response.json()
}

export function getPreferredRolePath(auth: PplAuthMe) {
  if (auth.roles.some((role) => role.name === "admin")) return "/admin/dashboard"
  if (auth.roles.some((role) => role.name === "owner")) return "/owner/dashboard"
  if (auth.roles.some((role) => role.name === "player")) return "/player/dashboard"
  if (auth.roles.some((role) => role.name === "viewer")) return "/viewer/dashboard"
  return "/viewer/dashboard"
}
