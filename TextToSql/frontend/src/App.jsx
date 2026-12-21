import { useEffect, useRef, useState } from 'react'

const demo = window.location.hostname.endsWith('.vercel.app')
const examples = demo ? [
  'Show products above 2000', 'Average price by category', 'Top 3 most expensive products',
] : [
  'Which five categories sold the most units?',
  'Show the ten most expensive products',
  'Count customers by country',
]

async function api(route, body) {
  const response = await fetch('/api/' + route, {
    method: body ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json', 'X-Text2SQL': '1' },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(35000),
  }).catch(() => { throw new Error('Could not reach the server. Please try again.') })
  const data = await response.json().catch(() => null)
  if (data?.success === false) throw new Error(data.error)
  if (!response.ok || !data) {
    throw Object.assign(new Error(data?.detail || 'Service unavailable. Please try again.'), { status: response.status })
  }
  return data
}

let googleScript

function loadGoogle() {
  if (!googleScript) {
    googleScript = new Promise((resolve, reject) => {
      const script = document.createElement('script')
      script.src = 'https://accounts.google.com/gsi/client'
      script.async = true
      script.onload = () => resolve(window.google.accounts.id)
      script.onerror = () => {
        googleScript = null
        script.remove()
        reject(new Error('Google sign-in could not load. Try email instead.'))
      }
      document.head.append(script)
    })
  }
  return googleScript
}

function GoogleButton({ clientId, oneTap, onCredential }) {
  const container = useRef(null)
  const [message, setMessage] = useState('Loading Google sign-in…')
  useEffect(() => {
    let active = true
    let cancelPrompt
    async function setup() {
      try {
        const google = await loadGoogle()
        if (!active) return
        const { nonce } = await api('google/challenge', {})
        if (!active) return
        google.initialize({
          client_id: clientId, nonce, ux_mode: 'popup', auto_select: false,
          use_fedcm_for_prompt: true,
          use_fedcm_for_button: true,
          prompt_parent_id: 'google-one-tap',
          callback: ({ credential }) => {
            if (active) onCredential(credential)
          },
        })
        google.renderButton(container.current, {
          theme: 'filled_black', size: 'large', text: 'continue_with',
          width: Math.min(360, container.current.clientWidth),
        })
        setMessage('')
        if (oneTap && location.protocol === 'https:' && !container.current.closest('dialog').querySelector('input:focus')) {
          cancelPrompt = () => google.cancel()
          google.prompt()
        }
      } catch (err) {
        if (active) setMessage(err.message)
      }
    }
    setup()
    return () => {
      active = false
      cancelPrompt?.()
    }
  }, [clientId, oneTap, onCredential])
  return <>
    <div id="google-one-tap" />
    <div className="google-button" ref={container} />
    {message && <small role="status">{message}</small>}
  </>
}

function Account({ mode, switchMode, signedIn, googleConfig }) {
  const dialog = useRef(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const signup = mode === 'signup'
  useEffect(() => {
    const node = dialog.current
    node.showModal()
    return () => node.close()
  }, [])

  async function authenticate(route, body) {
    if (pending) return
    setPending(true)
    setError('')
    try {
      const data = await api(route, body)
      signedIn(data.user)
    } catch (err) {
      setError(err.message)
    } finally {
      setPending(false)
    }
  }
  return <dialog ref={dialog} aria-labelledby="account-title"
    onCancel={e => pending ? e.preventDefault() : switchMode(null)}>
    <button className="close" aria-label="Close" disabled={pending} onClick={() => switchMode(null)}>×</button>
    <Brand />
    <h2 id="account-title">{signup ? 'Create account' : 'Welcome back'}</h2>
    <p>{signup ? 'Get access to the sample database.' : 'Sign in to run your questions.'}</p>
    {googleConfig.googleClientId && !pending && <>
      <GoogleButton clientId={googleConfig.googleClientId} oneTap={!signup}
        onCredential={credential => authenticate('google', { credential })} />
      <div className="divider">or use email</div>
    </>}
    {!googleConfig.googleClientId && googleConfig.development &&
      <small className="google-setup">Google sign-in needs a Google OAuth client ID.</small>}
    <form onFocus={event => {
      if (event.target.matches('input')) window.google?.accounts?.id?.cancel()
    }} onSubmit={event => {
      event.preventDefault()
      authenticate(mode, Object.fromEntries(new FormData(event.currentTarget)))
    }}>
      {signup && <label>Name<input name="name" autoComplete="name" maxLength={80} required /></label>}
      <label>Email<input name="email" type="email" autoComplete="email" maxLength={254} required /></label>
      <label>Password<input name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'}
        minLength={signup ? 12 : 1} maxLength={256} required /></label>
      {signup && <small>Use at least 12 characters.</small>}
      {error && <p role="alert">{error}</p>}
      <button className="primary" disabled={pending}>{pending ? 'Please wait…' : signup ? 'Create account →' : 'Sign in →'}</button>
    </form>
    <button className="switch" disabled={pending} onClick={() => switchMode(signup ? 'login' : 'signup')}>
      {signup ? 'Already registered? Sign in' : 'New here? Create an account'}
    </button>
  </dialog>
}

function Brand() {
  return <span className="brand"><img src="/favicon.svg" alt="" width="30" height="30" />Text<span>2</span>SQL</span>
}

function Preview() {
  return <div className="preview">
    <div className="bar"><span><i /> Sample query</span><span>SQLite</span></div>
    <div className="snippet">
      <code><b>SELECT</b> product_category, <em>SUM</em>(product_quantity) <b>AS</b> units<br/>
        <b>FROM</b> orders<br/><b>GROUP BY</b> product_category<br/><b>ORDER BY</b> units <b>DESC LIMIT</b> 5;</code>
    </div>
    <div className="chart">
      <div className="bar"><span>Units sold</span><span>Example data</span></div>
      {[['Electronics', 284], ['Home', 212], ['Clothing', 167], ['Sports', 113], ['Books', 78]].map(([name, value]) =>
        <div className="metric" key={name}><span>{name}</span><meter min="0" max="300" value={value} aria-label={name}/><strong>{value}</strong></div>)}
    </div>
  </div>
}

function Results({ result }) {
  const [notice, setNotice] = useState('')
  const panel = useRef(null)
  const answer = useRef(null)
  useEffect(() => {
    const heading = answer.current
    const top = panel.current
    const sqlHeight = heading.getBoundingClientRect().top - top.getBoundingClientRect().top
    const target = sqlHeight > window.innerHeight * 0.4 ? heading : top
    heading.focus({ preventScroll: true })
    target.scrollIntoView({
      block: 'start',
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    })
  }, [result])
  async function copy() {
    try {
      await navigator.clipboard.writeText(result.sql)
      setNotice('Copied')
    } catch {
      setNotice('Select the SQL to copy it manually.')
    }
  }
  return <section className="results" aria-label="Query results" ref={panel}>
    <div className="bar"><h3>Generated SQL</h3><button onClick={copy}>Copy SQL</button></div>
    <small role="status">{notice}</small>
    <pre>{result.sql}</pre>
    <div className="bar"><h3 ref={answer} tabIndex={-1}>Results</h3><span role="status">{result.truncated ? 'First 100 rows' : result.row_count + (result.row_count === 1 ? ' row' : ' rows')}</span></div>
    {result.row_count ? <div className="scroll" role="region" aria-label="Scrollable results" tabIndex={0}>
      <table><thead><tr>{result.columns.map(c => <th scope="col" key={c}>{c}</th>)}</tr></thead>
        <tbody>{result.results.map((row, index) => <tr key={index}>
          {result.columns.map(c => <td key={c}>{row[c] ?? 'NULL'}</td>)}
        </tr>)}</tbody>
      </table>
    </div> : <p>No matching rows. Try a broader question.</p>}
  </section>
}

const steps = [
  {
    image: 'question', title: 'Ask a question',
    text: 'Type “Top 3 most expensive products” in the workspace and select Generate SQL.',
    alt: 'The sample workspace with Top 3 most expensive products entered.',
  },
  {
    image: 'sql', title: 'Check the SQL',
    text: 'ORDER BY price DESC puts the highest prices first. LIMIT 3 keeps just the first three products.',
    alt: 'Generated SQL: SELECT * FROM products ORDER BY price DESC LIMIT 3;',
  },
  {
    image: 'results', title: 'Read the answer',
    text: 'The monitor tops the list at 12,500, followed by the desk at 5,600 and the chair at 3,900.',
    alt: 'Three product rows showing name, category, price and stock for Monitor, Desk and Chair.',
  },
]

function Walkthrough() {
  const [index, setIndex] = useState(0)
  const start = useRef(null)
  const step = steps[index]
  function move(delta) {
    setIndex(current => (current + delta + steps.length) % steps.length)
  }
  return <section className="wrap demo" id="demo" aria-label="How it works" aria-roledescription="carousel"
    onKeyDown={event => {
      if (event.key === 'ArrowLeft') move(-1)
      if (event.key === 'ArrowRight') move(1)
    }}>
    <div>
      <div className="tag">02 / How it works</div>
      <h2>From words to data.</h2>
      <p>Follow one question through the sample store.</p>
      <div className="steps">
        {steps.map(({ title }, i) => <button key={title} aria-current={i === index ? 'step' : undefined}
          onClick={() => setIndex(i)}><span>0{i + 1}</span>{title}</button>)}
      </div>
    </div>
    <div className="walkthrough">
      <figure aria-live="polite" aria-atomic="true">
        <div className="slide-image"
          onTouchStart={e => { start.current = e.touches.length === 1 ? e.touches[0] : null }}
          onTouchEnd={e => {
            if (!start.current) return
            const dx = e.changedTouches[0].clientX - start.current.clientX
            const dy = e.changedTouches[0].clientY - start.current.clientY
            start.current = null
            if (Math.abs(dx) > Math.max(45, Math.abs(dy))) move(dx < 0 ? 1 : -1)
          }}>
          <img key={step.image} src={`/walkthrough-${step.image}.jpg`} alt={step.alt} loading="lazy" />
        </div>
        <figcaption>{step.text}</figcaption>
      </figure>
      <div className="slide-controls">
        <small>Step {index + 1} of {steps.length}</small>
        <button aria-label="Previous slide" onClick={() => move(-1)}>←</button>
        <button aria-label="Next slide" onClick={() => move(1)}>→</button>
      </div>
    </div>
  </section>
}

export default function App() {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(!demo)
  const [mode, setMode] = useState(null)
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [sessionError, setSessionError] = useState('')
  const [googleConfig, setGoogleConfig] = useState({})
  const [busy, setBusy] = useState(false)
  const input = useRef(null)

  useEffect(() => {
    if (demo) return
    let active = true
    localStorage.removeItem('token')
    localStorage.removeItem('user')
    api('session').then(data => {
      if (active) {
        setUser(data.user)
        setGoogleConfig({ googleClientId: data.googleClientId, development: data.development })
      }
    })
      .catch(err => { if (active) setSessionError(err.message) })
      .finally(() => { if (active) setChecking(false) })
    return () => { active = false }
  }, [])

  async function logout() {
    setChecking(true)
    try {
      await api('logout', {})
      setUser(null)
      setResult(null)
      setQuestion('')
      setError('')
      setSessionError('')
    } catch (err) {
      setSessionError(err.message)
    } finally {
      setChecking(false)
    }
  }

  async function run(event) {
    event.preventDefault()
    if (busy || checking) return
    if (!question.trim()) return setError('Enter a question or choose an example.')
    if (!demo && !user) return setMode('login')
    setBusy(true)
    setResult(null)
    setError('')
    try {
      const data = await api('query', { question })
      setResult({ ...data, columns: data.columns ?? Object.keys(data.results[0] ?? {}) })
    } catch (err) {
      if (err.status === 401) {
        setUser(null)
        setMode('login')
      }
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return <>
    <header><nav className="wrap">
      <a href="#top"><Brand /></a>
      <div className="links"><a href="#query">Workspace</a><a href="#demo">How it works</a></div>
      <div className="actions">{demo ? <a className="primary" href="#query">Try demo</a> : user ? <>
        <span className="name">{user.name}</span><button disabled={busy || checking} onClick={logout}>Sign out</button>
      </> : <>
        <button disabled={checking} onClick={() => setMode('login')}>Sign in</button>
        <button className="primary" disabled={checking} onClick={() => setMode('signup')}>Sign up ↗</button>
      </>}</div>
    </nav></header>
    {sessionError && <p className="wrap" role="alert">{sessionError}</p>}
    <main>
      <section className="hero wrap">
        <div>
          <div className="tag"><i/> {demo ? 'Live demo · Sample products' : 'Natural language to SQL'}</div>
          <h1>Talk to your<br/><span>database.</span></h1>
          <p>Ask a question in plain English. See the SQL behind the answer and explore the results in a table.</p>
          <div className="cta"><a className="primary" href="#query">Start querying →</a><a href="#demo">How it works ↓</a></div>
        </div>
        <Preview />
      </section>
      <section id="query"><div className="wrap workspace">
        <div>
          <div className="tag">01 / Workspace</div>
          <h2>Ask your database.</h2>
          <p>{demo ? 'Explore ten sample products by price, category or stock. No account needed.' : 'Explore products, orders and customer locations in the sample store.'}</p>
          <div className="examples">
            {examples.map(q => <button key={q} disabled={busy} onClick={() => {
              setQuestion(q)
              setError('')
              setResult(null)
              input.current.focus()
            }}>{q}<span>↗</span></button>)}
          </div>
        </div>
        <form className="composer" onSubmit={run}>
          <div className="bar"><label htmlFor="question">Your question</label><span>Read-only</span></div>
          <textarea id="question" ref={input} value={question} onChange={e => {
            setQuestion(e.target.value)
            setResult(null)
            setError('')
          }} onKeyDown={e => {
            if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) e.currentTarget.form.requestSubmit()
          }} disabled={busy} maxLength={1000} placeholder="Which products cost more than 2,000?" />
          <small>{demo ? 'This demo uses rules to query sample products.' : 'Questions go to Google Gemini. Leave out private information.'}</small>
          {error && <p role="alert">{error}</p>}
          <div className="bar">
            <small>{question.length} / 1000</small>
            <button className="primary" disabled={busy || checking}>{busy ? 'Generating…' : (demo || user) ? 'Generate SQL →' : 'Sign in to query →'}</button>
          </div>
        </form>
        {result && <Results result={result}/>}
      </div></section>
      <Walkthrough />
    </main>
    <footer><div className="wrap"><Brand/><a href="#top">Back to top ↑</a></div></footer>
    {mode && <Account key={mode} mode={mode} switchMode={setMode} googleConfig={googleConfig} signedIn={account => {
      setUser(account)
      setSessionError('')
      setMode(null)
      setError('')
      if (question) input.current.focus()
    }}/>}
  </>
}
