import LogInCard from "../components/cards/LogInCard";
import loginBg from "../assets/loginBackground.jpg"

function Login() {

  return (
    <div
      className="w-screen h-dvh bg-cover bg-center flex items-center justify-center"
      style={{ backgroundImage: `url(${loginBg})` }}
    >
        <div className="absolute inset-0 bg-black/30"></div>
        <LogInCard />
    </div>
  );
}

export default Login;
