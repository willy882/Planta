from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime
import jwt
import hashlib
import json
from enum import Enum

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer()
JWT_SECRET = "your-secret-key-here"  # In production, use environment variable

# Enums
class UserRole(str, Enum):
    ADMIN = "admin"
    CLIENT = "client"

class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

# Models
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    password_hash: str
    role: UserRole
    name: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class UserCreate(BaseModel):
    email: str
    password: str
    name: str
    role: UserRole = UserRole.CLIENT

class UserLogin(BaseModel):
    email: str
    password: str

class Category(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class CategoryCreate(BaseModel):
    name: str
    description: str

class Plant(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    price: float
    description: str
    category_id: str
    stock: int
    images: List[str] = []  # Base64 encoded images
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class PlantCreate(BaseModel):
    name: str
    price: float
    description: str
    category_id: str
    stock: int
    images: List[str] = []

class PlantUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = None
    description: Optional[str] = None
    category_id: Optional[str] = None
    stock: Optional[int] = None
    images: Optional[List[str]] = None

class CartItem(BaseModel):
    plant_id: str
    quantity: int

class Cart(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    items: List[CartItem] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class Order(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    items: List[CartItem]
    total_amount: float
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class OrderCreate(BaseModel):
    items: List[CartItem]

# Utility functions
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password: str, hashed: str) -> bool:
    return hash_password(password) == hashed

def create_jwt_token(user_id: str, role: str) -> str:
    payload = {
        "user_id": user_id,
        "role": role,
        "exp": datetime.utcnow().timestamp() + 86400  # 24 hours
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def verify_jwt_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# Dependencies
async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = verify_jwt_token(token)
    user = await db.users.find_one({"id": payload["user_id"]})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return User(**user)

async def get_admin_user(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

# Auth Routes
@api_router.post("/register")
async def register(user_data: UserCreate):
    # Check if user already exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create new user
    user = User(
        email=user_data.email,
        password_hash=hash_password(user_data.password),
        name=user_data.name,
        role=user_data.role
    )
    
    await db.users.insert_one(user.dict())
    token = create_jwt_token(user.id, user.role.value)
    
    return {
        "token": token,
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role
        }
    }

@api_router.post("/login")
async def login(login_data: UserLogin):
    user = await db.users.find_one({"email": login_data.email})
    if not user or not verify_password(login_data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_jwt_token(user["id"], user["role"])
    return {
        "token": token,
        "user": {
            "id": user["id"],
            "email": user["email"],
            "name": user["name"],
            "role": user["role"]
        }
    }

@api_router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name,
        "role": current_user.role
    }

# Category Routes
@api_router.get("/categories", response_model=List[Category])
async def get_categories():
    categories = await db.categories.find().to_list(1000)
    return [Category(**category) for category in categories]

@api_router.post("/categories", response_model=Category)
async def create_category(category_data: CategoryCreate, admin_user: User = Depends(get_admin_user)):
    category = Category(**category_data.dict())
    await db.categories.insert_one(category.dict())
    return category

@api_router.delete("/categories/{category_id}")
async def delete_category(category_id: str, admin_user: User = Depends(get_admin_user)):
    result = await db.categories.delete_one({"id": category_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"message": "Category deleted successfully"}

# Plant Routes
@api_router.get("/plants", response_model=List[Plant])
async def get_plants(category_id: Optional[str] = None):
    query = {}
    if category_id:
        query["category_id"] = category_id
    
    plants = await db.plants.find(query).to_list(1000)
    return [Plant(**plant) for plant in plants]

@api_router.get("/plants/{plant_id}", response_model=Plant)
async def get_plant(plant_id: str):
    plant = await db.plants.find_one({"id": plant_id})
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    return Plant(**plant)

@api_router.post("/plants", response_model=Plant)
async def create_plant(plant_data: PlantCreate, admin_user: User = Depends(get_admin_user)):
    # Validate category exists
    category = await db.categories.find_one({"id": plant_data.category_id})
    if not category:
        raise HTTPException(status_code=400, detail="Category not found")
    
    # Limit images to 3
    if len(plant_data.images) > 3:
        raise HTTPException(status_code=400, detail="Maximum 3 images allowed per plant")
    
    plant = Plant(**plant_data.dict())
    await db.plants.insert_one(plant.dict())
    return plant

@api_router.put("/plants/{plant_id}", response_model=Plant)
async def update_plant(plant_id: str, plant_data: PlantUpdate, admin_user: User = Depends(get_admin_user)):
    plant = await db.plants.find_one({"id": plant_id})
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    
    update_data = plant_data.dict(exclude_unset=True)
    if update_data:
        if "images" in update_data and len(update_data["images"]) > 3:
            raise HTTPException(status_code=400, detail="Maximum 3 images allowed per plant")
        
        update_data["updated_at"] = datetime.utcnow()
        await db.plants.update_one({"id": plant_id}, {"$set": update_data})
    
    updated_plant = await db.plants.find_one({"id": plant_id})
    return Plant(**updated_plant)

@api_router.delete("/plants/{plant_id}")
async def delete_plant(plant_id: str, admin_user: User = Depends(get_admin_user)):
    result = await db.plants.delete_one({"id": plant_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Plant not found")
    return {"message": "Plant deleted successfully"}

# Cart Routes
@api_router.get("/cart")
async def get_cart(current_user: User = Depends(get_current_user)):
    cart = await db.carts.find_one({"user_id": current_user.id})
    if not cart:
        cart = Cart(user_id=current_user.id)
        await db.carts.insert_one(cart.dict())
    else:
        cart = Cart(**cart)
    
    # Get plant details for cart items
    cart_items_with_details = []
    for item in cart.items:
        plant = await db.plants.find_one({"id": item.plant_id})
        if plant:
            cart_items_with_details.append({
                "plant_id": item.plant_id,
                "quantity": item.quantity,
                "plant": Plant(**plant)
            })
    
    return {
        "id": cart.id,
        "user_id": cart.user_id,
        "items": cart_items_with_details,
        "total_amount": sum(item["quantity"] * item["plant"].price for item in cart_items_with_details)
    }

@api_router.post("/cart/add")
async def add_to_cart(cart_item: CartItem, current_user: User = Depends(get_current_user)):
    # Check if plant exists and has enough stock
    plant = await db.plants.find_one({"id": cart_item.plant_id})
    if not plant:
        raise HTTPException(status_code=404, detail="Plant not found")
    
    if plant["stock"] < cart_item.quantity:
        raise HTTPException(status_code=400, detail="Not enough stock available")
    
    # Get or create cart
    cart = await db.carts.find_one({"user_id": current_user.id})
    if not cart:
        cart = Cart(user_id=current_user.id)
        await db.carts.insert_one(cart.dict())
    else:
        cart = Cart(**cart)
    
    # Update cart items
    existing_item = next((item for item in cart.items if item.plant_id == cart_item.plant_id), None)
    if existing_item:
        existing_item.quantity += cart_item.quantity
    else:
        cart.items.append(cart_item)
    
    cart.updated_at = datetime.utcnow()
    await db.carts.update_one({"user_id": current_user.id}, {"$set": cart.dict()})
    
    return {"message": "Item added to cart successfully"}

@api_router.delete("/cart/remove/{plant_id}")
async def remove_from_cart(plant_id: str, current_user: User = Depends(get_current_user)):
    cart = await db.carts.find_one({"user_id": current_user.id})
    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")
    
    cart = Cart(**cart)
    cart.items = [item for item in cart.items if item.plant_id != plant_id]
    cart.updated_at = datetime.utcnow()
    
    await db.carts.update_one({"user_id": current_user.id}, {"$set": cart.dict()})
    return {"message": "Item removed from cart successfully"}

@api_router.delete("/cart/clear")
async def clear_cart(current_user: User = Depends(get_current_user)):
    await db.carts.update_one(
        {"user_id": current_user.id},
        {"$set": {"items": [], "updated_at": datetime.utcnow()}}
    )
    return {"message": "Cart cleared successfully"}

# Order Routes
@api_router.post("/orders", response_model=Order)
async def create_order(order_data: OrderCreate, current_user: User = Depends(get_current_user)):
    if not order_data.items:
        raise HTTPException(status_code=400, detail="Order must contain at least one item")
    
    total_amount = 0
    for item in order_data.items:
        plant = await db.plants.find_one({"id": item.plant_id})
        if not plant:
            raise HTTPException(status_code=404, detail=f"Plant {item.plant_id} not found")
        
        if plant["stock"] < item.quantity:
            raise HTTPException(status_code=400, detail=f"Not enough stock for plant {plant['name']}")
        
        total_amount += plant["price"] * item.quantity
    
    order = Order(
        user_id=current_user.id,
        items=order_data.items,
        total_amount=total_amount
    )
    
    await db.orders.insert_one(order.dict())
    
    # Update stock
    for item in order_data.items:
        await db.plants.update_one(
            {"id": item.plant_id},
            {"$inc": {"stock": -item.quantity}}
        )
    
    # Clear cart
    await db.carts.update_one(
        {"user_id": current_user.id},
        {"$set": {"items": [], "updated_at": datetime.utcnow()}}
    )
    
    return order

@api_router.get("/orders", response_model=List[Order])
async def get_orders(current_user: User = Depends(get_current_user)):
    query = {}
    if current_user.role == UserRole.CLIENT:
        query["user_id"] = current_user.id
    
    orders = await db.orders.find(query).to_list(1000)
    return [Order(**order) for order in orders]

@api_router.get("/orders/{order_id}", response_model=Order)
async def get_order(order_id: str, current_user: User = Depends(get_current_user)):
    order = await db.orders.find_one({"id": order_id})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    if current_user.role == UserRole.CLIENT and order["user_id"] != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return Order(**order)

@api_router.put("/orders/{order_id}/status")
async def update_order_status(order_id: str, status: OrderStatus, admin_user: User = Depends(get_admin_user)):
    result = await db.orders.update_one(
        {"id": order_id},
        {"$set": {"status": status, "updated_at": datetime.utcnow()}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Order not found")
    
    return {"message": "Order status updated successfully"}

# Admin Stats
@api_router.get("/admin/stats")
async def get_admin_stats(admin_user: User = Depends(get_admin_user)):
    total_plants = await db.plants.count_documents({})
    total_orders = await db.orders.count_documents({})
    total_users = await db.users.count_documents({"role": UserRole.CLIENT})
    
    # Calculate total revenue
    orders = await db.orders.find().to_list(1000)
    total_revenue = sum(order["total_amount"] for order in orders)
    
    return {
        "total_plants": total_plants,
        "total_orders": total_orders,
        "total_users": total_users,
        "total_revenue": total_revenue
    }

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()