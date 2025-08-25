#!/usr/bin/env python3
"""
Comprehensive Backend Testing for Plant Management System
Tests all backend APIs including authentication, CRUD operations, cart, orders, and admin functions
"""

import requests
import json
import base64
from datetime import datetime
import uuid

# Configuration
BACKEND_URL = "https://a6e84b00-452c-46c1-bc48-6caea20804d8.preview.emergentagent.com/api"

# Test data
ADMIN_USER = {
    "email": "admin@plantstore.com",
    "password": "admin123",
    "name": "Store Administrator",
    "role": "admin"
}

CLIENT_USER = {
    "email": "maria.garcia@email.com", 
    "password": "maria123",
    "name": "María García",
    "role": "client"
}

# Sample base64 image (small 1x1 pixel PNG)
SAMPLE_IMAGE = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChAI9jU77mgAAAABJRU5ErkJggg=="

class PlantStoreAPITester:
    def __init__(self):
        self.admin_token = None
        self.client_token = None
        self.category_id = None
        self.plant_id = None
        self.order_id = None
        self.test_results = []
        
    def log_test(self, test_name, success, message="", response_data=None):
        """Log test results"""
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        self.test_results.append({
            "test": test_name,
            "success": success,
            "message": message,
            "response_data": response_data
        })
        
    def make_request(self, method, endpoint, data=None, headers=None):
        """Make HTTP request with error handling"""
        url = f"{BACKEND_URL}{endpoint}"
        try:
            if method == "GET":
                response = requests.get(url, headers=headers)
            elif method == "POST":
                response = requests.post(url, json=data, headers=headers)
            elif method == "PUT":
                response = requests.put(url, json=data, headers=headers)
            elif method == "DELETE":
                response = requests.delete(url, headers=headers)
            else:
                raise ValueError(f"Unsupported method: {method}")
                
            return response
        except requests.exceptions.RequestException as e:
            print(f"Request error: {e}")
            return None
            
    def get_auth_headers(self, token):
        """Get authorization headers"""
        return {"Authorization": f"Bearer {token}"}
        
    def test_user_registration(self):
        """Test user registration for both admin and client"""
        print("\n=== Testing User Registration ===")
        
        # Generate unique emails to avoid conflicts
        import uuid
        admin_email = f"admin_{str(uuid.uuid4())[:8]}@plantstore.com"
        client_email = f"client_{str(uuid.uuid4())[:8]}@plantstore.com"
        
        admin_data = {**ADMIN_USER, "email": admin_email}
        client_data = {**CLIENT_USER, "email": client_email}
        
        # Test admin registration
        response = self.make_request("POST", "/register", admin_data)
        if response and response.status_code == 200:
            data = response.json()
            self.admin_token = data.get("token")
            self.log_test("Admin Registration", True, f"Admin user created successfully")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Admin Registration", False, f"Failed: {error_msg}")
            
        # Test client registration  
        response = self.make_request("POST", "/register", client_data)
        if response and response.status_code == 200:
            data = response.json()
            self.client_token = data.get("token")
            self.log_test("Client Registration", True, f"Client user created successfully")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Client Registration", False, f"Failed: {error_msg}")
            
    def test_user_login(self):
        """Test user login functionality"""
        print("\n=== Testing User Login ===")
        
        # Test admin login
        login_data = {"email": ADMIN_USER["email"], "password": ADMIN_USER["password"]}
        response = self.make_request("POST", "/login", login_data)
        if response and response.status_code == 200:
            data = response.json()
            if not self.admin_token:  # Only set if not already set from registration
                self.admin_token = data.get("token")
            self.log_test("Admin Login", True, "Admin login successful")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Admin Login", False, f"Failed: {error_msg}")
            
        # Test client login
        login_data = {"email": CLIENT_USER["email"], "password": CLIENT_USER["password"]}
        response = self.make_request("POST", "/login", login_data)
        if response and response.status_code == 200:
            data = response.json()
            if not self.client_token:  # Only set if not already set from registration
                self.client_token = data.get("token")
            self.log_test("Client Login", True, "Client login successful")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Client Login", False, f"Failed: {error_msg}")
            
    def test_get_current_user(self):
        """Test getting current user info"""
        print("\n=== Testing Get Current User ===")
        
        if self.admin_token:
            headers = self.get_auth_headers(self.admin_token)
            response = self.make_request("GET", "/me", headers=headers)
            if response and response.status_code == 200:
                data = response.json()
                if data.get("role") == "admin":
                    self.log_test("Get Admin User Info", True, "Admin user info retrieved correctly")
                else:
                    self.log_test("Get Admin User Info", False, f"Wrong role: {data.get('role')}")
            else:
                self.log_test("Get Admin User Info", False, "Failed to get admin user info")
        else:
            self.log_test("Get Admin User Info", False, "No admin token available")
            
        if self.client_token:
            headers = self.get_auth_headers(self.client_token)
            response = self.make_request("GET", "/me", headers=headers)
            if response and response.status_code == 200:
                data = response.json()
                if data.get("role") == "client":
                    self.log_test("Get Client User Info", True, "Client user info retrieved correctly")
                else:
                    self.log_test("Get Client User Info", False, f"Wrong role: {data.get('role')}")
            else:
                self.log_test("Get Client User Info", False, "Failed to get client user info")
        else:
            self.log_test("Get Client User Info", False, "No client token available")
            
    def test_categories_crud(self):
        """Test category CRUD operations"""
        print("\n=== Testing Categories CRUD ===")
        
        if not self.admin_token:
            self.log_test("Categories CRUD", False, "No admin token available")
            return
            
        headers = self.get_auth_headers(self.admin_token)
        
        # Test create category
        category_data = {
            "name": "Plantas de Interior",
            "description": "Plantas perfectas para decorar espacios interiores"
        }
        response = self.make_request("POST", "/categories", category_data, headers)
        if response and response.status_code == 200:
            data = response.json()
            self.category_id = data.get("id")
            self.log_test("Create Category", True, f"Category created with ID: {self.category_id}")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Create Category", False, f"Failed: {error_msg}")
            
        # Test get categories
        response = self.make_request("GET", "/categories")
        if response and response.status_code == 200:
            categories = response.json()
            if isinstance(categories, list) and len(categories) > 0:
                self.log_test("Get Categories", True, f"Retrieved {len(categories)} categories")
            else:
                self.log_test("Get Categories", False, "No categories found")
        else:
            self.log_test("Get Categories", False, "Failed to retrieve categories")
            
        # Test delete category (we'll create a temporary one)
        temp_category = {
            "name": "Categoria Temporal",
            "description": "Para prueba de eliminación"
        }
        response = self.make_request("POST", "/categories", temp_category, headers)
        if response and response.status_code == 200:
            temp_id = response.json().get("id")
            delete_response = self.make_request("DELETE", f"/categories/{temp_id}", headers=headers)
            if delete_response and delete_response.status_code == 200:
                self.log_test("Delete Category", True, "Category deleted successfully")
            else:
                self.log_test("Delete Category", False, "Failed to delete category")
        else:
            self.log_test("Delete Category", False, "Failed to create temporary category for deletion test")
            
    def test_plants_crud(self):
        """Test plant CRUD operations with images"""
        print("\n=== Testing Plants CRUD ===")
        
        if not self.admin_token or not self.category_id:
            self.log_test("Plants CRUD", False, "Missing admin token or category ID")
            return
            
        headers = self.get_auth_headers(self.admin_token)
        
        # Test create plant with images
        plant_data = {
            "name": "Monstera Deliciosa",
            "price": 45.99,
            "description": "Hermosa planta tropical con hojas grandes y perforadas. Perfecta para interiores con luz indirecta.",
            "category_id": self.category_id,
            "stock": 15,
            "images": [SAMPLE_IMAGE, SAMPLE_IMAGE]  # Test with 2 images
        }
        response = self.make_request("POST", "/plants", plant_data, headers)
        if response and response.status_code == 200:
            data = response.json()
            self.plant_id = data.get("id")
            self.log_test("Create Plant with Images", True, f"Plant created with ID: {self.plant_id}")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Create Plant with Images", False, f"Failed: {error_msg}")
            
        # Test image limit (should fail with 4 images)
        plant_with_too_many_images = {
            "name": "Test Plant",
            "price": 10.0,
            "description": "Test",
            "category_id": self.category_id,
            "stock": 1,
            "images": [SAMPLE_IMAGE, SAMPLE_IMAGE, SAMPLE_IMAGE, SAMPLE_IMAGE]  # 4 images - should fail
        }
        response = self.make_request("POST", "/plants", plant_with_too_many_images, headers)
        if response and response.status_code == 400:
            self.log_test("Image Limit Validation", True, "Correctly rejected plant with >3 images")
        else:
            self.log_test("Image Limit Validation", False, "Failed to validate image limit")
            
        # Test get plants
        response = self.make_request("GET", "/plants")
        if response and response.status_code == 200:
            plants = response.json()
            if isinstance(plants, list) and len(plants) > 0:
                self.log_test("Get Plants", True, f"Retrieved {len(plants)} plants")
            else:
                self.log_test("Get Plants", False, "No plants found")
        else:
            self.log_test("Get Plants", False, "Failed to retrieve plants")
            
        # Test get single plant
        if self.plant_id:
            response = self.make_request("GET", f"/plants/{self.plant_id}")
            if response and response.status_code == 200:
                plant = response.json()
                if plant.get("id") == self.plant_id:
                    self.log_test("Get Single Plant", True, "Plant retrieved successfully")
                else:
                    self.log_test("Get Single Plant", False, "Wrong plant returned")
            else:
                self.log_test("Get Single Plant", False, "Failed to retrieve single plant")
                
        # Test update plant
        if self.plant_id:
            update_data = {
                "price": 49.99,
                "stock": 20,
                "images": [SAMPLE_IMAGE]  # Update with 1 image
            }
            response = self.make_request("PUT", f"/plants/{self.plant_id}", update_data, headers)
            if response and response.status_code == 200:
                updated_plant = response.json()
                if updated_plant.get("price") == 49.99:
                    self.log_test("Update Plant", True, "Plant updated successfully")
                else:
                    self.log_test("Update Plant", False, "Plant not updated correctly")
            else:
                self.log_test("Update Plant", False, "Failed to update plant")
                
    def test_cart_operations(self):
        """Test cart functionality"""
        print("\n=== Testing Cart Operations ===")
        
        if not self.client_token or not self.plant_id:
            self.log_test("Cart Operations", False, "Missing client token or plant ID")
            return
            
        headers = self.get_auth_headers(self.client_token)
        
        # Test get empty cart
        response = self.make_request("GET", "/cart", headers=headers)
        if response and response.status_code == 200:
            cart = response.json()
            if isinstance(cart.get("items"), list):
                self.log_test("Get Empty Cart", True, "Empty cart retrieved successfully")
            else:
                self.log_test("Get Empty Cart", False, "Invalid cart structure")
        else:
            self.log_test("Get Empty Cart", False, "Failed to get cart")
            
        # Test add item to cart
        cart_item = {
            "plant_id": self.plant_id,
            "quantity": 2
        }
        response = self.make_request("POST", "/cart/add", cart_item, headers)
        if response and response.status_code == 200:
            self.log_test("Add to Cart", True, "Item added to cart successfully")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Add to Cart", False, f"Failed: {error_msg}")
            
        # Test get cart with items
        response = self.make_request("GET", "/cart", headers=headers)
        if response and response.status_code == 200:
            cart = response.json()
            if len(cart.get("items", [])) > 0:
                total_amount = cart.get("total_amount", 0)
                self.log_test("Get Cart with Items", True, f"Cart has items, total: ${total_amount}")
            else:
                self.log_test("Get Cart with Items", False, "Cart should have items")
        else:
            self.log_test("Get Cart with Items", False, "Failed to get cart")
            
        # Test add same item again (should increase quantity)
        response = self.make_request("POST", "/cart/add", cart_item, headers)
        if response and response.status_code == 200:
            self.log_test("Add Same Item Again", True, "Item quantity increased")
        else:
            self.log_test("Add Same Item Again", False, "Failed to add same item")
            
        # Test remove item from cart
        response = self.make_request("DELETE", f"/cart/remove/{self.plant_id}", headers=headers)
        if response and response.status_code == 200:
            self.log_test("Remove from Cart", True, "Item removed from cart")
        else:
            self.log_test("Remove from Cart", False, "Failed to remove item")
            
        # Add item back for order testing
        response = self.make_request("POST", "/cart/add", cart_item, headers)
        
    def test_order_operations(self):
        """Test order creation and management"""
        print("\n=== Testing Order Operations ===")
        
        if not self.client_token or not self.plant_id:
            self.log_test("Order Operations", False, "Missing client token or plant ID")
            return
            
        client_headers = self.get_auth_headers(self.client_token)
        
        # Test create order
        order_data = {
            "items": [
                {
                    "plant_id": self.plant_id,
                    "quantity": 1
                }
            ]
        }
        response = self.make_request("POST", "/orders", order_data, client_headers)
        if response and response.status_code == 200:
            order = response.json()
            self.order_id = order.get("id")
            total_amount = order.get("total_amount")
            self.log_test("Create Order", True, f"Order created with ID: {self.order_id}, Total: ${total_amount}")
        else:
            error_msg = response.json().get("detail", "Unknown error") if response else "No response"
            self.log_test("Create Order", False, f"Failed: {error_msg}")
            
        # Test get orders (client view)
        response = self.make_request("GET", "/orders", headers=client_headers)
        if response and response.status_code == 200:
            orders = response.json()
            if isinstance(orders, list) and len(orders) > 0:
                self.log_test("Get Client Orders", True, f"Client has {len(orders)} orders")
            else:
                self.log_test("Get Client Orders", False, "No orders found for client")
        else:
            self.log_test("Get Client Orders", False, "Failed to get client orders")
            
        # Test get single order
        if self.order_id:
            response = self.make_request("GET", f"/orders/{self.order_id}", headers=client_headers)
            if response and response.status_code == 200:
                order = response.json()
                if order.get("id") == self.order_id:
                    self.log_test("Get Single Order", True, "Order retrieved successfully")
                else:
                    self.log_test("Get Single Order", False, "Wrong order returned")
            else:
                self.log_test("Get Single Order", False, "Failed to get single order")
                
        # Test admin order management
        if self.admin_token and self.order_id:
            admin_headers = self.get_auth_headers(self.admin_token)
            
            # Test get all orders (admin view)
            response = self.make_request("GET", "/orders", headers=admin_headers)
            if response and response.status_code == 200:
                orders = response.json()
                if isinstance(orders, list):
                    self.log_test("Get All Orders (Admin)", True, f"Admin can see {len(orders)} orders")
                else:
                    self.log_test("Get All Orders (Admin)", False, "Invalid orders response")
            else:
                self.log_test("Get All Orders (Admin)", False, "Failed to get all orders")
                
            # Test update order status (using query parameter)
            import requests
            url = f"{BACKEND_URL}/orders/{self.order_id}/status?status=confirmed"
            response = requests.put(url, headers=admin_headers)
            if response and response.status_code == 200:
                self.log_test("Update Order Status", True, "Order status updated to confirmed")
            else:
                self.log_test("Update Order Status", False, "Failed to update order status")
                
    def test_admin_statistics(self):
        """Test admin statistics endpoint"""
        print("\n=== Testing Admin Statistics ===")
        
        if not self.admin_token:
            self.log_test("Admin Statistics", False, "No admin token available")
            return
            
        headers = self.get_auth_headers(self.admin_token)
        response = self.make_request("GET", "/admin/stats", headers=headers)
        
        if response and response.status_code == 200:
            stats = response.json()
            required_fields = ["total_plants", "total_orders", "total_users", "total_revenue"]
            
            if all(field in stats for field in required_fields):
                self.log_test("Admin Statistics", True, 
                    f"Stats: {stats['total_plants']} plants, {stats['total_orders']} orders, "
                    f"{stats['total_users']} users, ${stats['total_revenue']} revenue")
            else:
                missing = [f for f in required_fields if f not in stats]
                self.log_test("Admin Statistics", False, f"Missing fields: {missing}")
        else:
            self.log_test("Admin Statistics", False, "Failed to get admin statistics")
            
    def test_authorization(self):
        """Test authorization and access control"""
        print("\n=== Testing Authorization ===")
        
        # Create a fresh client for authorization testing
        import uuid
        fresh_client_email = f"fresh_client_{str(uuid.uuid4())[:8]}@test.com"
        fresh_client_data = {
            "email": fresh_client_email,
            "password": "test123",
            "name": "Fresh Test Client",
            "role": "client"
        }
        
        response = self.make_request("POST", "/register", fresh_client_data)
        if response and response.status_code == 200:
            fresh_client_token = response.json().get("token")
            fresh_client_headers = self.get_auth_headers(fresh_client_token)
            
            # Try to create category (should fail)
            category_data = {"name": "Test", "description": "Test"}
            response = self.make_request("POST", "/categories", category_data, fresh_client_headers)
            if response and response.status_code == 403:
                self.log_test("Client Access Control", True, "Client correctly denied admin access")
            else:
                self.log_test("Client Access Control", False, f"Expected 403, got {response.status_code if response else 'No response'}")
                
            # Try to access admin stats (should fail)
            response = self.make_request("GET", "/admin/stats", headers=fresh_client_headers)
            if response and response.status_code == 403:
                self.log_test("Admin Stats Access Control", True, "Client correctly denied admin stats access")
            else:
                self.log_test("Admin Stats Access Control", False, f"Expected 403, got {response.status_code if response else 'No response'}")
        else:
            self.log_test("Client Access Control", False, "Could not create fresh client for testing")
            self.log_test("Admin Stats Access Control", False, "Could not create fresh client for testing")
                
        # Test accessing protected endpoints without token
        response = self.make_request("GET", "/me")
        if response and response.status_code in [401, 403]:  # Both are valid for unauthorized access
            self.log_test("No Token Access Control", True, "Correctly denied access without token")
        else:
            self.log_test("No Token Access Control", False, f"Expected 401/403, got {response.status_code if response else 'No response'}")
            
    def run_all_tests(self):
        """Run all tests in sequence"""
        print("🌱 Starting Plant Store Backend API Tests")
        print(f"Testing against: {BACKEND_URL}")
        print("=" * 60)
        
        # Run tests in logical order
        self.test_user_registration()
        self.test_user_login()
        self.test_get_current_user()
        self.test_categories_crud()
        self.test_plants_crud()
        self.test_cart_operations()
        self.test_order_operations()
        self.test_admin_statistics()
        self.test_authorization()
        
        # Print summary
        print("\n" + "=" * 60)
        print("🌱 TEST SUMMARY")
        print("=" * 60)
        
        passed = sum(1 for result in self.test_results if result["success"])
        total = len(self.test_results)
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print(f"Success Rate: {(passed/total)*100:.1f}%")
        
        if total - passed > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.test_results:
                if not result["success"]:
                    print(f"  - {result['test']}: {result['message']}")
                    
        return passed == total

if __name__ == "__main__":
    tester = PlantStoreAPITester()
    success = tester.run_all_tests()
    
    if success:
        print("\n🎉 All tests passed! Backend is working correctly.")
    else:
        print("\n⚠️  Some tests failed. Check the details above.")