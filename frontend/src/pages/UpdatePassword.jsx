import UpdatePasswordCard from "../components/cards/UpdatePasswordCard.jsx";
import forgotPassBg from "../assets/forgotPasswordBackground.jpg";

function UpdatePassword() {
  return (
    <div
      className="w-screen h-dvh bg-cover bg-center flex items-center justify-center"
      style={{ backgroundImage: `url(${forgotPassBg})` }}
    >
      <div className="absolute inset-0 bg-black/30"></div>
      <UpdatePasswordCard />
    </div>
  );
}

export default UpdatePassword;