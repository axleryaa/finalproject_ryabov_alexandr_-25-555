"""Domain models for ValutaTrade Hub.

Contains user, wallet, and portfolio entities used by business logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Optional

from .utils import (
    format_dt,
    parse_dt,
    pseudo_hash_password,
    validate_amount,
    validate_currency_code,
    validate_password,
    validate_username,
)
from .exceptions import InsufficientFundsError


class User:
    """System user.

    Attributes:
        _user_id: Unique user id.
        _username: Username.
        _hashed_password: One-way pseudo password hash.
        _salt: User-specific salt.
        _registration_date: Registration datetime (UTC).
    """

    def __init__(
        self,
        user_id: int,
        username: str,
        hashed_password: str,
        salt: str,
        registration_date: datetime,
    ) -> None:
        """Create a User.

        Args:
            user_id: Unique identifier.
            username: Username.
            hashed_password: Stored password hash.
            salt: Stored salt.
            registration_date: Registration datetime.
        """
        self._user_id = int(user_id)
        self.username = username
        self._hashed_password = str(hashed_password)
        self._salt = str(salt)
        self._registration_date = registration_date

    @property
    def user_id(self) -> int:
        """Return user id."""
        return self._user_id

    @property
    def username(self) -> str:
        """Return username."""
        return self._username

    @username.setter
    def username(self, value: str) -> None:
        """Set username with validation.

        Args:
            value: New username.

        Raises:
            ValueError: If username is empty.
        """
        self._username = validate_username(value)

    @property
    def hashed_password(self) -> str:
        """Return stored password hash."""
        return self._hashed_password

    @property
    def salt(self) -> str:
        """Return stored salt."""
        return self._salt

    @property
    def registration_date(self) -> datetime:
        """Return registration date."""
        return self._registration_date

    def get_user_info(self) -> dict:
        """Return user info without sensitive fields.

        Returns:
            dict: Public user info (no password hash).
        """
        return {
            "user_id": self._user_id,
            "username": self._username,
            "registration_date": format_dt(self._registration_date),
        }

    def change_password(self, new_password: str) -> None:
        """Change password by updating stored hash.

        Args:
            new_password: New plain password.

        Raises:
            ValueError: If password does not meet requirements.
        """
        new_password = validate_password(new_password)
        self._hashed_password = pseudo_hash_password(new_password, self._salt)

    def verify_password(self, password: str) -> bool:
        """Verify password against stored hash.

        Args:
            password: Plain password to check.

        Returns:
            bool: True if password is valid.
        """
        try:
            password = validate_password(password)
        except ValueError:
            return False
        return pseudo_hash_password(password, self._salt) == self._hashed_password

    def to_json(self) -> dict:
        """Serialize user to JSON-serializable dict.

        Returns:
            dict: User fields for storage.
        """
        return {
            "user_id": self._user_id,
            "username": self._username,
            "hashed_password": self._hashed_password,
            "salt": self._salt,
            "registration_date": format_dt(self._registration_date),
        }

    @staticmethod
    def from_json(data: dict) -> "User":
        """Deserialize user from dict.

        Args:
            data: Dict data loaded from storage.

        Returns:
            User: User instance.
        """
        return User(
            user_id=data["user_id"],
            username=data["username"],
            hashed_password=data["hashed_password"],
            salt=data["salt"],
            registration_date=parse_dt(data["registration_date"]),
        )


class Wallet:
    """Wallet for a single currency.

    Attributes:
        currency_code: Currency code (e.g. "USD", "BTC").
        _balance: Current balance.
    """

    def __init__(self, currency_code: str, balance: float = 0.0) -> None:
        """Create wallet.

        Args:
            currency_code: Currency code.
            balance: Initial balance.
        """
        self.currency_code = validate_currency_code(currency_code)
        self.balance = float(balance)

    @property
    def balance(self) -> float:
        """Return current balance."""
        return self._balance

    @balance.setter
    def balance(self, value: float) -> None:
        """Set balance with validation.

        Args:
            value: New balance.

        Raises:
            ValueError: If balance is not a number or is negative.
        """
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError("Баланс должен быть числом")
        value = float(value)
        if value < 0:
            raise ValueError("Баланс не может быть отрицательным")
        self._balance = value

    def deposit(self, amount: float) -> None:
        """Increase balance.

        Args:
            amount: Amount to deposit (> 0).

        Raises:
            ValueError: If amount is invalid.
        """
        amount = validate_amount(amount)
        self.balance = self.balance + amount

    def withdraw(self, amount: float) -> None:
        """Decrease balance if enough funds.

        Args:
            amount: Amount to withdraw (> 0).

        Raises:
            ValueError: If amount is invalid.
            InsufficientFundsError: If balance is insufficient.
        """
        amount = validate_amount(amount)
        if amount > self.balance:
            raise InsufficientFundsError(
                available=self.balance,
                required=amount,
                code=self.currency_code,
            )
        self.balance = self.balance - amount

    def get_balance_info(self) -> str:
        """Return a human-readable balance info string."""
        return f"{self.currency_code}: {self.balance:.4f}"

    def to_json(self) -> dict:
        """Serialize wallet for storage."""
        return {"balance": self.balance}

    @staticmethod
    def from_json(currency_code: str, data: dict) -> "Wallet":
        """Deserialize wallet from storage dict.

        Args:
            currency_code: Currency code.
            data: Wallet dict from storage.

        Returns:
            Wallet: Wallet instance.
        """
        return Wallet(currency_code=currency_code, balance=data.get("balance", 0.0))


class Portfolio:
    """User portfolio containing wallets.

    Attributes:
        _user: User owner.
        _user_id: User id.
        _wallets: Mapping of currency code to Wallet.
    """

    def __init__(self, user: User, wallets: Optional[Dict[str, Wallet]] = None) -> None:
        """Create portfolio.

        Args:
            user: Portfolio owner.
            wallets: Initial wallets mapping.
        """
        self._user = user
        self._user_id = user.user_id
        self._wallets: Dict[str, Wallet] = wallets or {}

    @property
    def user(self) -> User:
        """Return portfolio owner (read-only)."""
        return self._user

    @property
    def user_id(self) -> int:
        """Return owner user id."""
        return self._user_id

    @property
    def wallets(self) -> Dict[str, Wallet]:
        """Return a copy of wallets mapping (read-only view)."""
        return dict(self._wallets)

    def add_currency(self, currency_code: str) -> Wallet:
        """Add new currency wallet to portfolio.

        Args:
            currency_code: Currency code to add.

        Returns:
            Wallet: Created wallet.

        Raises:
            ValueError: If currency already exists or code is invalid.
        """
        currency_code = validate_currency_code(currency_code)
        if currency_code in self._wallets:
            raise ValueError(f"Кошелёк '{currency_code}' уже существует")
        wallet = Wallet(currency_code=currency_code, balance=0.0)
        self._wallets[currency_code] = wallet
        return wallet

    def get_wallet(self, currency_code: str) -> Optional[Wallet]:
        """Get wallet by currency code.

        Args:
            currency_code: Currency code.

        Returns:
            Wallet | None: Wallet if exists.
        """
        currency_code = validate_currency_code(currency_code)
        return self._wallets.get(currency_code)

    def get_total_value(self, base_currency: str = "USD", exchange_rates: Optional[dict] = None) -> float:
        """Calculate total portfolio value in base currency.

        Args:
            base_currency: Currency code to convert everything to.
            exchange_rates: Optional mapping with rates, e.g. {"BTC_USD": 59337.21}.

        Returns:
            float: Total value in base currency.

        Raises:
            ValueError: If a required conversion rate is missing.
        """
        base_currency = validate_currency_code(base_currency)
        exchange_rates = exchange_rates or {}

        total = 0.0
        for code, wallet in self._wallets.items():
            if code == base_currency:
                total += wallet.balance
                continue
            pair = f"{code}_{base_currency}"
            if pair in exchange_rates:
                total += wallet.balance * float(exchange_rates[pair])
                continue
            inv = f"{base_currency}_{code}"
            if inv in exchange_rates and float(exchange_rates[inv]) != 0:
                total += wallet.balance / float(exchange_rates[inv])
                continue
            raise ValueError(f"Не удалось получить курс для {code}→{base_currency}")
        return total

    def to_json(self) -> dict:
        """Serialize portfolio for storage."""
        return {
            "user_id": self._user_id,
            "wallets": {code: wallet.to_json() for code, wallet in self._wallets.items()},
        }

    @staticmethod
    def from_json(user: User, data: dict) -> "Portfolio":
        """Deserialize portfolio from storage dict.

        Args:
            user: Owner user.
            data: Portfolio dict from storage.

        Returns:
            Portfolio: Portfolio instance.
        """
        wallets_data = data.get("wallets", {}) or {}
        wallets = {code: Wallet.from_json(code, w) for code, w in wallets_data.items()}
        return Portfolio(user=user, wallets=wallets)


@dataclass(frozen=True)
class TradeResult:
    """Trade operation summary container."""

    currency: str
    amount: float
    rate: float
    base_currency: str
    wallet_before: float
    wallet_after: float
    estimated_base_value: float



