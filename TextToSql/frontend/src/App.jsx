
import { useEffect, useState } from "react";

function App() {

  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [sql, setSql] = useState("");
  const [results, setResults] = useState([]);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [showSignup, setShowSignup] = useState(false);
  const [showSignin, setShowSignin] = useState(false);

  const [signupName, setSignupName] = useState("");
  const [signupEmail, setSignupEmail] = useState("");
  const [signupPassword, setSignupPassword] = useState("");

  const [signinEmail, setSigninEmail] = useState("");
  const [signinPassword, setSigninPassword] = useState("");

  const [user, setUser] = useState(null);


  // 👇 PUT IT HERE
  useEffect(() => {
    const savedUser = localStorage.getItem("user");

    if (savedUser) {
      setUser(JSON.parse(savedUser));
    }
  }, []);

  return (
    <div className="app">

      {/* NAVBAR */}
      <nav className="navbar">
        <div className="logo">TEXT<span>2</span>SQL</div>

        <div className="nav-links">
          <a href="#how-it-works">How it works</a>
          <a href="#demo">Demo</a>
          <a href="#about">About</a>
        </div>

     <div className="nav-actions">
  {user ? (
  <div className="user-menu">
    <span className="user-name">
      Hi, {user.name}
    </span>

    <button
      className="signin-button"
      onClick={() => {
        setUser(null);
        localStorage.removeItem("user");
        localStorage.removeItem("token");
        setSuccess("");
      }}
    >
      Logout
    </button>
  </div>
) : (
  <div className="nav-actions">
    <button
      className="signin-button"
      onClick={() => setShowSignin(true)}
    >
      Sign In
    </button>

    <button
      className="signup-button"
      onClick={() => setShowSignup(true)}
    >
      Sign Up →
    </button>
  </div>
)}
      </div>
</nav>


      {/* HERO */}
      <main className="hero">

        {/* LEFT — TEXT */}
        <section className="hero-content">

          <p className="eyebrow">
            AI POWERED • TEXT TO SQL
          </p>

          <h1>
            Talk to your
            <br />
            <span>database.</span>
          </h1>

          <p className="hero-description">
            Ask questions in plain English.
            Let AI turn your words into SQL,
            validate the query, and return the answer.
          </p>

          <button className="primary-button">
            Start querying →
          </button>

        </section>


        {/* RIGHT — VIDEO */}
        <section className="video-container" id="demo">

          <div className="video-header">
            <span>01</span>
            <span>HOW IT WORKS</span>
          </div>

          <div className="video-placeholder">

            <div className="play-button">
              ▶
            </div>

            <p>
              See how Text-to-SQL works
            </p>

          </div>

        </section>

      </main>

      {/* QUERY SECTION */}
<section className="query-section">

  <div className="query-intro">
    <span className="section-number">02</span>

    <h2>
      Ask your
      <br />
      <span>database.</span>
    </h2>

    <p>
      Describe what you want to know in plain English.
      Text2SQL will generate the SQL query for you.
    </p>
  </div>

  <div className="query-box">

    <div className="query-label">
      <span>YOUR QUESTION</span>
      <span>TEXT → SQL</span>
    </div>

    <textarea
  placeholder="e.g. Show products where price is greater than 2000"
  rows="4"
  value={question}
  onChange={(e) => setQuestion(e.target.value)}
/>

    <div className="query-footer">

      <span className="hint">
        Ask anything about your database
      </span>

<button
  className="generate-button"
onClick={async () => {
  if (!question.trim()) {
    setError("Please enter a question.");
    return;
  }

  setLoading(true);
  setSql("");
  setResults([]);
  setError("");

  try {
    const token = localStorage.getItem("token");

    if (!token) {
      setLoading(false);
      setError("Please sign in to use Text-to-SQL.");
      setShowSignin(true);
      return;
    }


const response = await fetch(
  "http://127.0.0.1:8000/api/query",
  {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${token}`,
    },
    body: JSON.stringify({
      question: question,
    }),
  }
);

      const data = await response.json();

      console.log("Backend response:", data);

      if (!data.success) {

  if (
    data.error === "Authentication required." ||
    data.error === "Invalid or expired token."
  ) {
    localStorage.removeItem("token");
    localStorage.removeItem("user");

    setUser(null);
    setError("Your session has expired. Please sign in again.");
    setShowSignin(true);

    return;
  }

  setError(data.error || "Something went wrong.");
  return;
}

      setSql(data.sql);
      setResults(data.results);

    } catch (err) {
      console.error("Backend error:", err);

      setError(
        "Unable to connect to the backend."
      );

    } finally {
      setLoading(false);
    }
  }}
>
  {loading ? "Generating..." : "Generate SQL →"}
</button>
{error && (
  <div className="error-message">
    <span>⚠</span>

    <div>
      <strong>Login failed</strong>
      <p>{error}</p>
    </div>

  </div>
)}

    </div>

  </div>

</section>

{/* RESULTS SECTION */}
<section className="results-section">

  <div className="results-header">
    <div>
      <span className="section-number">03</span>

      <h2>
        From words
        <br />
        <span>to data.</span>
      </h2>
    </div>

    <p>
      See exactly what SQL was generated
      and explore the returned data.
    </p>
  </div>


  <div className="results-grid">

    {/* GENERATED SQL */}
    <div className="result-panel">

      <div className="panel-header">
        <span>GENERATED SQL</span>
        <span>SQLITE</span>
      </div>

   <div className="code-preview">
  {sql ? (
    <pre>{sql}</pre>
  ) : (
    <span className="empty-state">
      Your generated SQL will appear here.
    </span>
  )}
</div>

    </div>


    {/* RESULTS */}
    <div className="result-panel">

      <div className="panel-header">
        <span>QUERY RESULTS</span>
        <span>3 ROWS</span>
      </div>
<div className="table-preview">

  {results.length > 0 ? (

    <>
      <div className="table-row table-heading">
        {Object.keys(results[0]).map((column) => (
          <span key={column}>{column}</span>
        ))}
      </div>

      {results.map((row, index) => (
        <div className="table-row" key={index}>
          {Object.values(row).map((value, i) => (
            <span key={i}>
              {String(value)}
            </span>
          ))}
        </div>
      ))}
    </>

  ) : (

    <div className="empty-results">
      Query results will appear here.
    </div>

  )}

</div>

    </div>

  </div>

</section>



      {/* BOTTOM INFO */}
      <section className="features" id="how-it-works">

        <div className="feature">
          <span>01</span>
          <h3>Ask</h3>
          <p>
            Ask your database questions using natural language.
          </p>
        </div>

        <div className="feature">
          <span>02</span>
          <h3>Generate</h3>
          <p>
            Gemini converts your question into SQL.
          </p>
        </div>

        <div className="feature">
          <span>03</span>
          <h3>Validate</h3>
          <p>
            Queries are checked before execution.
          </p>
        </div>

        <div className="feature">
          <span>04</span>
          <h3>Explore</h3>
          <p>
            Get your database results instantly.
          </p>
        </div>

      </section>
      
{/* Success Message */}
{success && (
  <div className="success-message">
    <span>✓</span>

    <div>
      <strong>Account created successfully</strong>
      <p>Your account is ready. You can now sign in.</p>
    </div>
  </div>
)}



{/* Signup Modal */}


   {showSignup && (
  <div
    className="signup-overlay"
    onClick={() => setShowSignup(false)}
  >
    <div
      className="signup-modal"
      onClick={(e) => e.stopPropagation()}
    >

      <button
        className="close-button"
        onClick={() => setShowSignup(false)}
      >
        ×
      </button>

      <span className="section-number">
        JOIN TEXT2SQL
      </span>

      <h2>
        Create your
        <br />
        <span>account.</span>
      </h2>

      <p className="signup-description">
        Create an account to start querying your
        database with natural language.
      </p>

      <input
        type="text"
        placeholder="Your name"
        value={signupName}
        onChange={(e) => setSignupName(e.target.value)}
      />

      <input
        type="email"
        placeholder="Email address"
        value={signupEmail}
        onChange={(e) => setSignupEmail(e.target.value)}
      />

     <input
       type="password"
       placeholder="Password"
       value={signupPassword}
       onChange={(e) => setSignupPassword(e.target.value)}
    />

      {error && (
  <div className="error-message">
    <span>⚠</span>

    <div>
      <strong>Login failed</strong>
      <p>{error}</p>
    </div>
  </div>
)}

<button
  className="modal-signup-button"
  onClick={async () => {

    setError("");

    if (!signinEmail.trim() || !signinPassword) {
      setError("Please enter your email and password.");
      return;
    }

    try {

      const response = await fetch(
        "http://127.0.0.1:8000/api/signup",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name: signupName,
            email: signupEmail,
            password: signupPassword,
          }),
        }
      );

      const data = await response.json();

      console.log("Signup response:", data);

      if (!data.success) {
        setError(data.error || "Signup failed.");
        return;
      }

   setUser(data.user);
  setSuccess(`Welcome back, ${data.user.name}!`);

setShowSignin(false);

      setSignupName("");
      setSignupEmail("");
      setSignupPassword("");

    } catch (err) {

      console.error("Signup error:", err);

      setError("Unable to connect to the backend.");

    }
  }}
>
  Create Account →
</button>

    </div>
  </div>
)}
{/* Sign In Modal */}
{showSignin && (
  <div
    className="signup-overlay"
    onClick={() => setShowSignin(false)}
  >
    <div
      className="signup-modal"
      onClick={(e) => e.stopPropagation()}
    >

      <button
        className="close-button"
        onClick={() => setShowSignin(false)}
      >
        ×
      </button>

      <span className="section-number">
        WELCOME BACK
      </span>

      <h2>
        Sign
        <br />
        <span>in.</span>
      </h2>

      <p className="signup-description">
        Sign in to continue querying your database
        with natural language.
      </p>

      <input
        type="email"
        placeholder="Email address"
        value={signinEmail}
        onChange={(e) => setSigninEmail(e.target.value)}
      />

      <input
        type="password"
        placeholder="Password"
        value={signinPassword}
        onChange={(e) => setSigninPassword(e.target.value)}
      />

     <button
  className="modal-signup-button"
  onClick={async () => {

    setError("");

    if (!signinEmail.trim() || !signinPassword) {
      setError("Please enter your email and password.");
      return;
    }

    try {

      const response = await fetch(
        "http://127.0.0.1:8000/api/login",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            email: signinEmail,
            password: signinPassword,
          }),
        }
      );

      const data = await response.json();

      console.log("Login response:", data);

      if (!data.success) {
        setError(data.error || "Login failed.");
        return;
      }

setUser(data.user);

localStorage.setItem(
  "user",
  JSON.stringify(data.user)
);

localStorage.setItem(
  "token",
  data.token
);

setSuccess(`Welcome back, ${data.user.name}!`);

     setShowSignin(false);

      setSigninEmail("");
      setSigninPassword("");

    } catch (err) {

      console.error("Login error:", err);

      setError("Unable to connect to the backend.");

    }
  }}
>
  Sign In →
</button>

    </div>
  </div>
)}

   
    </div>
  );
}

export default App;