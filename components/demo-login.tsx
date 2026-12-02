"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"
import { ArrowLeft, ArrowRight, Shield, Users } from "lucide-react"
import { getPplAuthMe, getPreferredRolePath } from "@/lib/ppl-auth"
import { createPplSupabaseBrowserClient } from "@/lib/supabase-client"

export function DemoLogin() {
  const router = useRouter()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(false)

  const signIn = async () => {
    setError("")

    if (!email || !password) {
      setError("Enter your email address and password.")
      return
    }

    setLoading(true)
    try {
      const supabase = createPplSupabaseBrowserClient()
      const { data, error: signInError } = await supabase.auth.signInWithPassword({ email, password })

      if (signInError || !data.session?.access_token) {
        setError(signInError?.message ?? "Could not sign in.")
        return
      }

      const auth = await getPplAuthMe(data.session.access_token)
      router.push(getPreferredRolePath(auth))
      router.refresh()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not sign in.")
    } finally {
      setLoading(false)
    }
  }

  return <main className="login-page">
    <header className="login-header">
      <Link href="/" className="app-brand"><span className="app-brand-mark">P<span>.</span></span><span>POLITICAL<br />PREMIER LEAGUE</span></Link>
      <Link className="login-back" href="/"><ArrowLeft size={15} /> Public homepage</Link>
    </header>
    <div className="login-layout">
      <section className="login-intro">
        <span className="workspace-eyebrow">PPL · INAUGURAL SEASON</span>
        <h1>Welcome to<br /><em>the league.</em></h1>
        <p>Sign in with an account authorized in Supabase. Workspace access is determined by server-side role assignments.</p>
        <div className="login-feature"><Users size={17} /><span>Role-specific PPL workspaces</span></div>
        <div className="login-feature"><Shield size={17} /><span>Authenticated Supabase sessions</span></div>
        <span className="login-watermark">PPL <b>·</b> 25</span>
      </section>
      <section className="login-card">
        <div className="login-card-heading">
          <span className="workspace-eyebrow">SECURE SIGN-IN</span>
          <h2>Enter the league office.</h2>
          <p>Use your Supabase email and password.</p>
        </div>
        <label className="login-label" htmlFor="login-email">EMAIL ADDRESS</label>
        <input id="login-email" className="login-input" type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={(event) => setEmail(event.target.value)} />
        <label className="login-label" htmlFor="login-password">PASSWORD</label>
        <input id="login-password" className="login-input" type="password" autoComplete="current-password" placeholder="••••••••" value={password} onChange={(event) => setPassword(event.target.value)} />
        <button className="login-submit" onClick={signIn} disabled={loading}>{loading ? "Signing in…" : "Sign in"}<ArrowRight size={16} /></button>
        {error && <p className="login-error" role="alert">{error}</p>}
        <div className="login-disclaimer"><Shield size={15} /><span>Roles are assigned by the PPL backend and database. Role selection is not sent to the server.</span></div>
      </section>
    </div>
    <footer className="login-footer">PPL · AN INDEPENDENT FICTIONAL SPORTS CONCEPT <span>SUPABASE AUTHENTICATION</span></footer>
  </main>
}
